"""Module to produce Neuromancer cloud viewer configurations for StarMap Cloud Volumes."""

from enum import Enum
import json
import logging
from urllib import parse

from starmap.common import io_lib

# Default colors for the first 6 channels of an image.
COLORS = ['red', 'green', 'blue', 'yellow', 'cyan', 'magenta']


class Shader(Enum):
    """Defines supported shader types."""
    DEFAULT = 0
    COLORMAP_JET = 1
    MULTI_CHANNEL = 2
    SINGLE_CHANNEL = 3


def create_payload(layers):
    """Create Neuroglancer URL payload, including the shader, for viewing a set of layers."""
    layer_config_list = []
    for layer in layers:
        path = layer['path']
        shader_type = layer['shader']
        shader_scale = layer.get('shader_scale', 1.0)
        info_file = '%s/info' % layer['path']

        if path.startswith('gs://'):
            from google.cloud import storage
            storage_client = io_lib.get_storage_client()
            blob = storage.Blob.from_string(info_file)
            info_str = blob.download_as_string(storage_client)
            info = json.loads(info_str)
        else:
            info = json.load(open(info_file))
            logging.warning('Assuming file is being served via local webhost.')
            #path = 'http://localhost:8000%s' % path
            path = 'http://localhost%s' % path

        layer_config = {'name': layer['name'], 'source': 'precomputed://' + path, 'type': 'image'}

        if shader_type == Shader.COLORMAP_JET:
            quantiles = info['quantiles']
            low = quantiles[0][0]
            high = quantiles[-1][0]
            layer_config['shader'] = create_colormap_jet_shader(low, high, shader_scale)
        elif shader_type == Shader.MULTI_CHANNEL:
            quantiles = info['quantiles']
            dtype_name = info['data_type']
            bound_list = zip(quantiles[0], quantiles[-1])  # Per channel min and max
            layer_config['shader'] = create_shader(bound_list, dtype_name, colors=COLORS)
        elif shader_type == Shader.SINGLE_CHANNEL:
            quantiles = info['quantiles']
            dtype_name = info['data_type']
            bound_list = zip(quantiles[0], quantiles[-1])  # Per channel min and max
            layer_config['shader'] = create_shader(bound_list, dtype_name, colors=['grey'])

        layer_config_list.append(layer_config)

    config = {'layers': layer_config_list, 'layout': 'xy'}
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
            f'#uicontrol float brightness{chan} slider(default=0, min=-1, max=1, step=0.05)',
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
