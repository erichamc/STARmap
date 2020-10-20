"""Module to produce Neuromancer cloud viewer configurations for StarMap Cloud Volumes."""

import json
import math
from urllib import parse

import dask.array as da
import numpy as np
import neuroglancer as ng

from starmap import io

# Default colors for the first 6 channels of an image.
COLORS = ['red', 'green', 'blue', 'yellow', 'cyan', 'magenta']


class ViewerError(Exception):
    """Error occurred when creating viewer information."""


def layout(path, name_prefix, rounds):
    rounds = list(rounds)
    paths = []
    for rnd in rounds:
        name = f'{name_prefix}-R{rnd}'
        path_rnd = io.join(path, 'cv', f'R{rnd}')
        paths.append((name, path_rnd))
    return paths


def nb_display_link(viewer_url, data_paths, annotations=None, text='link'):
    """Display a link in an jupyter notebook."""
    from IPython.core.display import display, HTML  # pylint: disable=import-outside-toplevel
    url = get_url(viewer_url, data_paths, annotations)
    display(HTML(f'<a href="{url}" target="_blank">{text}</a><br>'))


def get_url(viewer_url, data_paths, annotations=None):
    """Creates a neuroglancer URL for viewing a stage of a StarMap dataset."""
    state = viewer_state(data_paths, annotations)
    state_str = json.dumps(state.to_json(), ensure_ascii=True)
    payload = parse.quote(state_str)
    return '%s/#!%s' % (viewer_url, payload)


def viewer_state(data_paths, annotations=None):
    """Creates a neuroglancer ViewerState object for viewing a stage of a StarMap dataset."""
    num_paths = len(data_paths)
    num_rows = int(math.sqrt(num_paths))
    num_cols = math.ceil(num_paths / num_rows)

    resolution_xyz = None

    state = ng.ViewerState()
    state.layout = ng.column_layout([ng.row_layout(children=[]) for _ in range(num_rows)])

    for idx, (name, path) in enumerate(data_paths):
        path_cv = 'precomputed://' + io.join(path, 'cv')
        path_viz = io.join(path, 'viz')
        path_stats = io.join(path, 'stats')

        with io.fopen(f'{path_viz}/info', 'r') as info_file:
            info = json.load(info_file)
        resolution_xyz = info['scales'][0]['resolution']
        layer_type = info['type']
        channel_names = info['metadata']['channel_names']

        if layer_type == 'image':
            shader = round_details(path_stats, channel_names)
            state.layers[name] = ng.ImageLayer(source=path_cv, shader=shader)
        elif layer_type == 'segmentation':
            state.layers[name] = ng.SegmentationLayer(source=path_cv)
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


def round_details(path_stats, channel_names):
    """Create fragment shader code for rendering images in cloud viewer.

    See:
    https://github.com/google/neuroglancer/blob/master/src/neuroglancer/sliceview/image_layer_rendering.md
    """

    bins = da.from_zarr(io.join(path_stats, 'bins.zarr')).compute(scheduler='synchronous')
    hist = da.from_zarr(io.join(path_stats, 'hist.zarr')).compute(scheduler='synchronous')
    cumsum = np.cumsum(hist, axis=1).T / np.sum(hist, axis=1)

    def get_quantile(quantile):
        bin_q = np.apply_along_axis(lambda x: np.searchsorted(x, quantile), axis=0, arr=cumsum)
        return bins[bin_q]

    range_min = get_quantile(0.9)
    range_max = get_quantile(0.99)
    range_max = np.maximum(range_max, range_min + 15)

    window_min = get_quantile(0.001)
    window_max = get_quantile(0.995)
    window_max = np.maximum(window_max, window_min + 100)

    ranges = [list(r) for r in zip(range_min, range_max)]
    windows = [list(w) for w in zip(window_min, window_max)]

    shader = create_shader(ranges, windows, channel_names)
    return shader


def create_shader(ranges, windows, names):
    assert len(ranges) == len(windows)
    assert len(ranges) == len(names)

    controls = []
    calculations = ['vec3 value = vec3(0., 0., 0.);']

    # Only display as many channels as there are colors
    num_channels = min(len(COLORS), len(ranges))
    for chan in range(num_channels):
        name = names[chan]
        if name is None or name == 'null':
            name = 'null_chan%d' % chan
        rng = list(ranges[chan])
        window = list(windows[chan])
        controls.extend([
            f'#uicontrol int onoff_{name} slider(min=0, max=1, default=1)',
            f'#uicontrol vec3 color_{name} color(default="{COLORS[chan]}")',
            f'#uicontrol invlerp norm_{name}(range={rng}, window={window}, channel={chan})',
        ])
        calculations.append(f'value += float(onoff_{name}) * color_{name} * norm_{name}();')

    controls = '\n'.join(controls)
    calculations = '\n  '.join(calculations)

    shader = f"""
{controls}

void main() {{
  {calculations}

  emitRGB(value);
}}
"""
    return shader
