"""Module to produce Neuromancer cloud viewer configurations for StarMap Cloud Volumes."""
from enum import Enum
import json
from urllib import parse

from distributed.worker import logger

from . import io
from . import storage

# Default colors for the first 6 channels of an image.
COLORS = ['red', 'green', 'blue', 'yellow', 'cyan', 'magenta']


class ViewerError(Exception):
    """Error occurred when creating viewer information."""


class Shader(Enum):
    """Supported shader types."""
    NONE = 0
    COLORMAP_JET = 1
    MULTI_CHANNEL = 2
    SINGLE_CHANNEL = 3


class ControlType(Enum):
    """Supported shader controls for color rendering."""
    NONE = 0
    MIN_MAX = 1
    BRIGHTNESS_CONTRAST = 2


def display_link(viewer_url, data_server, dataset, stages, rnds=None, control_type=ControlType.BRIGHTNESS_CONTRAST):
    from IPython.core.display import display, HTML  # pylint: disable=import-outside-toplevel
    url = get_url(viewer_url, data_server, dataset, stages, rnds, control_type)
    display(HTML(f'<a href="{url}" target="_blank">link</a><br>'))


def get_url(viewer_url, data_server, dataset, stages, rnds=None, control_type=ControlType.BRIGHTNESS_CONTRAST):
    layer_configs = []
    layout_list = []
    for stage in stages:
        config = get_layer_config_stage(data_server, dataset, stage, rnds)
        layer_configs.extend(config)
        layout_list.append({'layers': [c['name'] for c in config], 'type': 'viewer', 'layout': 'xy'})
    payload = create_payload(layer_configs, layout_list, control_type)
    url = '%s/#!%s' % (viewer_url, payload)
    return url


def get_layer_config_stage(data_dir, dataset, stage, rnds=None, store='cv'):
    if rnds is None:
        rnds = storage.get_rounds(data_dir, dataset, stage)
    return [get_layer_config(data_dir, dataset, stage, rnd=rnd, store=store) for rnd in rnds]


def get_layer_config(data_dir, dataset, stage, rnd=None, fov=None, store='cv'):
    path = storage.dataset_path(data_dir, dataset, stage, rnd=rnd, fov=fov)
    path = io.join(path, store)
    name = f'{dataset}-{stage}'
    if rnd:
        name += f'-R{rnd}'
    if fov:
        name += f'-F{fov}'

    if stage in {'raw', 'stitched', 'deconv', 'registered'}:
        shader = Shader.MULTI_CHANNEL
    else:
        logger.warning('Using multi-channel shader for unrecognized stage: %s', stage)
        shader = Shader.MULTI_CHANNEL

    return {'name': name, 'path': path, 'shader': shader}


def create_payload(layers, layout_list, control_type, store='cv'):
    """Create Neuroglancer URL payload, including the shader, for viewing a set of layers."""
    layer_config_list = []
    for layer in layers:
        path = layer['path']
        shader_type = layer['shader']
        shader_scale = layer.get('shader_scale', 1.0)

        if store == 'cv':
            source = 'precomputed://' + path
            with io.fopen(f'{path}/info', 'r') as info_file:
                info = json.load(info_file)
                image_type = info['type']
                dtype_name = info['data_type']
        elif store == 'zarr_n5':
            source = 'n5://' + path
            with io.fopen(f'{path}/attributes.json', 'r') as attributes_file:
                attributes = json.load(attributes_file)
                logger.warning('Assuming all zarr_n5 stores are image types for viewing')
                image_type = 'image'
                dtype_name = attributes['dataType']
        else:
            raise ValueError('Invalid data store for viewing: %s' % store)

        with io.fopen(f'{path}/stats.json', 'r') as stats_file:
            stats = json.load(stats_file)

        layer_config = {'name': layer['name'], 'source': source, 'type': image_type, 'opacity': 1}

        if control_type != ControlType.NONE:
            quantiles = stats['quantiles']
            arr_min = stats['min']
            arr_max = stats['max']

            if shader_type == Shader.COLORMAP_JET:
                layer_config['shader'] = create_colormap_jet_shader(arr_min, arr_max, shader_scale)
            elif shader_type == Shader.MULTI_CHANNEL:
                layer_config['shader'] = create_shader(arr_min, arr_max, quantiles, dtype_name, COLORS, control_type)
            elif shader_type == Shader.SINGLE_CHANNEL:
                layer_config['shader'] = create_shader(arr_min, arr_max, quantiles, dtype_name, ['grey'], control_type)

        layer_config_list.append(layer_config)

    config = {'layers': layer_config_list, 'layout': {'type': 'row', 'children': layout_list}}
    config_str = json.dumps(config, ensure_ascii=True)
    payload = parse.quote(config_str)
    return payload


def create_colormap_jet_shader(low, high, scale):
    """Create fragment shader code for rendering single-channel images with colorjet mapping."""
    return f"""
void main () {{
  float norm = (float(getDataValue().value) - {low:.2f}) / {high:.2f};
  emitRGB(colormapJet(norm) / {scale:.2f});
}}
"""


def create_shader(arr_min, arr_max, quantiles, dtype_name, colors, control_type):
    """Create fragment shader code for rendering images in cloud viewer.

    See:
    https://github.com/google/neuroglancer/blob/master/src/neuroglancer/sliceview/image_layer_rendering.md
    """
    # if len(arr_min) != len(arr_max) or len(arr_min) != len(quantiles[0]):
    #     raise ViewerError('Incorrect sizes for min/max/quantiles arrays: %d/%d/%d' % (len(arr_min), len(arr_max),
    #                                                                                   (len(quantiles[0]))))

    controls = []
    calculations = ['vec3 zeros = vec3(0., 0., 0.);']
    sums = []

    if dtype_name == 'float32':
        suffix = ''
    else:  # 'uint8', 'uint16', 'uint32', or 'uint64' are in structs with a .value member.
        suffix = '.value'

    # Only display as many channels as there are colors
    num_channels = min(len(colors), len(arr_min))
    for chan in range(num_channels):
        color = colors[chan]

        chan_min = arr_min[chan]
        chan_max = arr_max[chan]

        controls.append(f'#uicontrol vec3 color{chan} color(default="{color}")')

        if control_type == ControlType.MIN_MAX:
            min_default = int(quantiles[3][chan])
            max_default = int(quantiles[99][chan])
            controls.extend([
                f'#uicontrol float minimum{chan} slider(default={min_default}, min={chan_min}, max={chan_max}, step=1)',
                f'#uicontrol float maximum{chan} slider(default={max_default}, min={chan_min}, max={chan_max}, step=1)',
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

    return f"""
{controls}

void main() {{
  {calculations}

  emitRGB({sums});
}}
"""
