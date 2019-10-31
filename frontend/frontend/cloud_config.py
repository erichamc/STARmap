"""Module to produce Neuromancer cloud viewer configurations for StarMap Cloud Volumes."""

import json
from urllib import parse

from google.cloud import storage
from starmap.common import io_lib


COLORS = ['red', 'green', 'blue', 'yellow', 'cyan', 'magenta']

def create_payload(layers):
    """Create Neuroglancer URL payload, including the shader, for viewing a set of layers."""
    layer_config_list = []
    for layer in layers:
        layer_config = {
            'name': layer['name'],
            'source': 'precomputed://' + layer['path'],
            'type': 'image',
        }

        info_file = '%s/info' % layer['path']
        if info_file.startswith('gs://'):
            storage_client = io_lib.get_storage_client()
            blob = storage.Blob.from_string(info_file)
            info_str = blob.download_as_string(storage_client)
            info = json.loads(info_str)
        else:
            info = json.load(open(info_file))
        quantiles = info.get('quantiles')
        if quantiles:
            layer_config['shader'] = create_shader(zip(quantiles[2], quantiles[18]))   # 10% -> 90%

        layer_config_list.append(layer_config)

    config = {'layers': layer_config_list, 'layout': '4panel'}
    config_str = json.dumps(config, ensure_ascii=True)
    payload = parse.quote(config_str)
    return payload


def create_shader(bound_list):
    """Create fragment shader code for rendering images in cloud viewer.

    See:
    https://github.com/google/neuroglancer/blob/master/src/neuroglancer/sliceview/image_layer_rendering.md
    """
    controls = []
    calculations = []
    sums = []
    # Length of the following is the shorter of bound_list and COLORS.
    for chan, (bounds, color) in enumerate(zip(bound_list, COLORS)):
        lower, upper = bounds
        span = upper - lower
        controls.extend([
            f'#uicontrol vec3 color{chan} color(default="{color}")',
            f'#uicontrol float brightness{chan} slider(min=-1, max=1)',
            f'#uicontrol float contrast{chan} slider(min=-3, max=3, step=0.01)',
        ])
        calculations.extend([
            f'float norm{chan} = (float(getDataValue({chan}).value) - {lower:.2f}) / {span:.2f};',
            f'vec3 val{chan} = color{chan} * (norm{chan} + brightness{chan}) * exp(contrast{chan});'
        ])
        sums.append(f'val{chan}')
    controls = '\n'.join(controls)
    calculations = '\n    '.join(calculations)
    sums = ' + '.join(sums)
    return f"""
{controls}

void main() {{
    {calculations}

    emitRGB({sums});
}}
"""
