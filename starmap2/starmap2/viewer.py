"""Module to produce Neuromancer cloud viewer configurations for StarMap Cloud Volumes."""
import logging

from enum import Enum
import json
from urllib import parse

from . import io
from . import storage

# Default colors for the first 6 channels of an image.
COLORS = ['red', 'green', 'blue', 'yellow', 'cyan', 'magenta']


class Shader(Enum):
    """Defines supported shader types."""
    NONE = 0
    COLORMAP_JET = 1
    MULTI_CHANNEL = 2
    SINGLE_CHANNEL = 3


def get_url(viewer_ip, layer_configs, file_remap=None):
    payload = create_payload(layer_configs, file_remap)
    return '%s/#!%s' % (viewer_ip, payload)


def get_layer_config_stage(data_dir, dataset, stage, rnds):
    return [get_layer_config(data_dir, dataset, stage, rnd) for rnd in rnds]


def get_layer_config(data_dir, dataset, stage, rnd=None, fov=None):
    path = storage.dataset_path(data_dir, dataset, stage, rnd, fov)
    path = io.sm_join(path, 'cv')
    name = f'{dataset}-{stage}'
    if rnd:
        name += f'-R{rnd}'
    if fov:
        name += f'-F{fov}'

    if stage in {'raw', 'stitched', 'deconv', 'registered'}:
        shader = Shader.MULTI_CHANNEL
    else:
        logging.warning('Using multi-channel shader for unrecognized stage: %s', stage)
        shader = Shader.MULTI_CHANNEL

    return {'name': name, 'path': path, 'shader': shader}


def create_payload(layers, file_remap=None):
    """Create Neuroglancer URL payload, including the shader, for viewing a set of layers."""
    layer_config_list = []
    for layer in layers:
        path = layer['path']
        shader_type = layer['shader']
        shader_scale = layer.get('shader_scale', 1.0)

        with io.sm_open(f'{path}/info', 'r') as info_file:
            info = json.load(info_file)

        with io.sm_open(f'{path}/stats', 'r') as stats_file:
            stats = json.load(stats_file)

        if file_remap:
            path = path.replace(*file_remap)
        layer_config = {'name': layer['name'], 'source': 'precomputed://' + path, 'type': info['type']}
        dtype_name = info['data_type']
        bound_list = list(zip(stats['min'], stats['max']))  # Per channel min and max

        if shader_type == Shader.COLORMAP_JET:
            layer_config['shader'] = create_colormap_jet_shader(bound_list, shader_scale)
        elif shader_type == Shader.MULTI_CHANNEL:
            layer_config['shader'] = create_shader(bound_list, dtype_name, colors=COLORS)
        elif shader_type == Shader.SINGLE_CHANNEL:
            layer_config['shader'] = create_shader(bound_list, dtype_name, colors=['grey'])

        layer_config_list.append(layer_config)

    config = {'layers': layer_config_list, 'layout': 'xy'}
    config_str = json.dumps(config, ensure_ascii=True)
    payload = parse.quote(config_str)
    return payload


def create_colormap_jet_shader(bound_list, scale):
    """Create fragment shader code for rendering single-channel images with colorjet mapping."""
    low = bound_list[0][0]
    high = bound_list[0][1]
    return f"""
void main () {{
  float norm = (float(getDataValue().value) - {low:.2f}) / {high:.2f};
  emitRGB(colormapJet(norm) / {scale:.2f});
}}
"""


def create_shader(bound_list, dtype_name, colors):
    """Create fragment shader code for rendering images in cloud viewer.

    See:
    https://github.com/google/neuroglancer/blob/master/src/neuroglancer/sliceview/image_layer_rendering.md
    """
    controls = []
    calculations = ['vec3 zeros = vec3(0., 0., 0.);']
    sums = []

    if dtype_name == 'float32':
        suffix = ''
    else:  # 'uint8', 'uint16', 'uint32', or 'uint64' are in structs with a .value member.
        suffix = '.value'

    # Length of the following is the shorter of bound_list and colors.
    for chan, (bounds, color) in enumerate(zip(bound_list, colors)):
        lower, upper = bounds
        span = upper - lower
        controls.extend([
            f'#uicontrol vec3 color{chan} color(default="{color}")',
            f'#uicontrol float brightness{chan} slider(default=-0.05, min=-1, max=1, step=0.05)',
            f'#uicontrol float contrast{chan} slider(default=1.5, min=-5, max=5, step=0.1)',
        ])
        calculations.extend([
            f'float norm{chan} = (float(getDataValue({chan}){suffix}) - {lower:.2f}) / {span:.2f};',
            f'vec3 val{chan} = color{chan} * (norm{chan} + brightness{chan}) * exp(contrast{chan});',
            f'val{chan} = max(val{chan}, zeros);'
        ])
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
