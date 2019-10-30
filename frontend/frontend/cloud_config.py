"""Module to produce Neuromancer cloud viewer configurations for StarMap Cloud Volumes."""

import json
from urllib import parse

from google.cloud import storage
import numpy as np

# TODO: Move this to the environment
CLOUD_VIEWER_IP = 'http://34.70.88.164'
COLORS = ['red', 'green', 'blue', 'yellow', 'cyan', 'magenta']

def create_url(layers):
    storage_client = storage.Client()
    layer_config_list = []
    for layer in layers:
        info_file = '%s/info' % layer['path']
        blob = storage.Blob.from_string(info_file)
        info = blob.download_as_string(storage_client)
        quantiles = info['quantiles']

        shader = create_shader(zip(quantiles[2], quantiles[18]))   # 10% -> 90%

        layer_config = {
            'name': layer['name'],
            'source': 'precomputed://' + layer['path'],
            'type': 'image',
            'shader': shader,
        }
        layer_config_list.append(layer_config)

    config = {'layers': layer_config_list, 'layout': '4panel'}
    config_str = json.dumps(config, ensure_ascii=True)
    config_data = parse.quote(config_str)
    return '%s/#!%s' % (CLOUD_VIEWER_IP, config_data)


def create_shader(bound_list):
    controls = []
    calculations = []
    sums = []
    for chan, (bounds, color) in enumerate(zip(bound_list, COLORS)):  # Length is the shorter of bound_list, COLORS
        lower, upper = bounds
        span = upper - lower
        controls.extend([
            f'#uicontrol vec3 color{chan} color(default="{color}")',
            f'#uicontrol float brightness{chan} slider(min=-1, max=1)',
            f'#uicontrol float contrast{chan} slider(min=-3, max=3, step=0.01)',
        ])
        calculations.extend([
            f'float norm{chan} = (float(getDataValue({chan}).value) - {lower:.2f}) / {span:.2f};',
            f'float val{chan} = color{chan} * (norm{chan} + brightness{chan}) * exp(contrast{chan});'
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
