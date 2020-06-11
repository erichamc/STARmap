"""Module to produce Neuromancer cloud viewer configurations for StarMap Cloud Volumes."""

from enum import Enum
import json
import math
from urllib import parse

import dask.array as da
import numpy as np
import neuroglancer as ng

from . import io

# Default colors for the first 6 channels of an image.
COLORS = ['red', 'green', 'blue', 'yellow', 'cyan', 'magenta']


class ViewerError(Exception):
    """Error occurred when creating viewer information."""


class ControlType(Enum):
    """Supported shader controls for color rendering."""
    MIN_MAX = 0
    BRIGHTNESS_CONTRAST = 1


def layout(path, name_prefix, rounds):
    rounds = list(rounds)
    paths = []
    for rnd in rounds:
        name = f'{name_prefix}-R{rnd}'
        path_rnd = io.join(path, 'cv', f'R{rnd}')
        paths.append((name, path_rnd))
    return paths


def nb_display_link(viewer_url, data_paths, annotations=None, control_type=ControlType.MIN_MAX, text='link'):
    """Display a link in an jupyter notebook."""
    from IPython.core.display import display, HTML  # pylint: disable=import-outside-toplevel
    url = get_url(viewer_url, data_paths, annotations, control_type)
    display(HTML(f'<a href="{url}" target="_blank">{text}</a><br>'))


def get_url(viewer_url, data_paths, annotations=None, control_type=ControlType.MIN_MAX):
    """Creates a neuroglancer URL for viewing a stage of a StarMap dataset."""
    state = viewer_state(data_paths, annotations, control_type)
    state_str = json.dumps(state.to_json(), ensure_ascii=True)
    payload = parse.quote(state_str)
    return '%s/#!%s' % (viewer_url, payload)


def viewer_state(data_paths, annotations=None, control_type=ControlType.MIN_MAX):
    """Creates a neuroglancer ViewerState object for viewing a stage of a StarMap dataset."""
    num_paths = len(data_paths)
    num_rows = int(math.sqrt(num_paths))
    num_cols = math.ceil(num_paths / num_rows)

    resolution_xyz = None

    state = ng.ViewerState()
    state.layout = ng.column_layout([ng.row_layout(children=[]) for _ in range(num_rows)])

    for idx, (name, path) in enumerate(data_paths):
        path_cv = io.join(path, 'cv')
        path_stats = io.join(path, 'stats')
        with io.fopen(f'{path_cv}/info', 'r') as info_file:
            info = json.load(info_file)
        layer_type = info['type']
        if layer_type == 'image':
            shader, resolution_xyz = round_details(path_stats, info, control_type)
            state.layers[name] = ng.ImageLayer(source='precomputed://' + path_cv, shader=shader)
        elif layer_type == 'segmentation':
            state.layers[name] = ng.SegmentationLayer(source='precomputed://' + path_cv)
        else:
            raise ValueError('Unknown layer type: %s' % layer_type)

        row = idx // num_cols
        layers = [name]
        if annotations:
            layers.extend(annotations.keys())
        state.layout.children[row].children.append(ng.LayerGroupViewer(layers=layers, layout='xy'))

    if annotations:
        # Note that annotation coordinates come in z, y, x order; but neuroglancer shows x, y, z
        dimensions = ng.CoordinateSpace(names=['x', 'y', 'z'], units='nm', scales=resolution_xyz)
        for name, annotation_layer in annotations.items():
            color = annotation_layer['color']
            points = annotation_layer['points']
            annotation_list = [
                ng.PointAnnotation(id=label, point=point_zyx[::-1]) for label, point_zyx in points.items()
            ]
            state.layers[name] = ng.LocalAnnotationLayer(dimensions=dimensions,
                                                         annotations=annotation_list,
                                                         annotation_color=color)

    return state


def round_details(path, info, control_type):
    """Create fragment shader code for rendering images in cloud viewer.

    See:
    https://github.com/google/neuroglancer/blob/master/src/neuroglancer/sliceview/image_layer_rendering.md
    """
    MINIMUM_DEFAULT_MIN = 110
    MINIMUM_DEFAULT_MAX = 150

    dtype_name = info['data_type']
    resolution_xyz = info['scales'][0]['resolution']

    hist = da.from_zarr(io.join(path, 'hist.zarr')).compute(scheduler='synchronous')
    bins = da.from_zarr(io.join(path, 'bins.zarr')).compute(scheduler='synchronous')

    cumsum = np.cumsum(hist, axis=1).T / np.sum(hist, axis=1)
    bin_15 = np.apply_along_axis(lambda x: np.searchsorted(x, 0.15), axis=0, arr=cumsum)
    bin_99 = np.apply_along_axis(lambda x: np.searchsorted(x, 0.99, side='right'), axis=0, arr=cumsum)
    min_default = np.clip(bins[bin_15], a_min=MINIMUM_DEFAULT_MIN, a_max=None)
    max_default = np.clip(bins[bin_99], a_min=MINIMUM_DEFAULT_MAX, a_max=None)

    def extremes(d):
        """Return index of first and last non-zero entries in 1-d array."""
        nonzero = np.nonzero(d)
        nonzero = nonzero[0]
        return nonzero[np.array((0, -1))]

    extremes = np.apply_along_axis(extremes, axis=1, arr=hist)
    arr_min = extremes[:, 0]
    arr_max = extremes[:, 1]
    shader = create_shader(dtype_name, arr_min, arr_max, min_default, max_default, control_type)
    return shader, resolution_xyz


def create_shader(dtype_name, arr_min, arr_max, min_default, max_default, control_type):
    controls = []
    calculations = ['vec3 zeros = vec3(0., 0., 0.);']
    sums = []

    if dtype_name == 'float32':
        suffix = ''
    else:  # 'uint8', 'uint16', 'uint32', or 'uint64' are in structs with a .value member.
        suffix = '.value'

    # Only display as many channels as there are colors
    num_channels = min(len(COLORS), len(arr_min))
    for chan in range(num_channels):
        color = COLORS[chan]

        chan_min = arr_min[chan]
        chan_max = arr_max[chan]

        controls.append(f'#uicontrol vec3 color{chan} color(default="{color}")')

        if control_type == ControlType.MIN_MAX:
            controls.extend([
                f'#uicontrol float minimum{chan} slider(default={min_default[chan]}, min={chan_min}, max={chan_max}, step=1)',
                f'#uicontrol float maximum{chan} slider(default={max_default[chan]}, min={chan_min}, max={chan_max}, step=1)',
            ])
            calculations.extend([
                (f'float norm{chan} = (float(getDataValue({chan}){suffix}) - minimum{chan}) / '
                 f'float(maximum{chan} - minimum{chan});'),
                f'vec3 val{chan} = color{chan} * norm{chan};',
            ])
        elif control_type == ControlType.BRIGHTNESS_CONTRAST:
            span = chan_max - chan_min
            controls.extend([
                f'#uicontrol float brightness{chan} slider(default=0, min=-1.5, max=1.5, step=0.001)',
                f'#uicontrol float contrast{chan} slider(default=1.7, min=-10, max=10, step=0.1)',
            ])
            calculations.extend([
                f'float norm{chan} = (float(getDataValue({chan}){suffix}) - {chan_min:.2f}) / {span:.2f};',
                f'vec3 val{chan} = color{chan} * (norm{chan} + brightness{chan}) * exp(contrast{chan});',
            ])

        # Do not let values go negative, otherwise adding to other rounds goes awry.
        calculations.append(f'val{chan} = max(val{chan}, zeros);')
        sums.append(f'val{chan}')
    controls = '\n'.join(controls)
    calculations = '\n  '.join(calculations)
    sums = ' + '.join(sums)

    shader = f"""
{controls}

void main() {{
  {calculations}

  emitRGB({sums});
}}
"""
    return shader
