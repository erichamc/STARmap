"""Module to produce Neuromancer cloud viewer configurations for StarMap Cloud Volumes."""

import json
from urllib import parse

CLOUD_VIEWER_IP = 'http://34.70.88.164'

# TODO: Read the image information from the path and construct more meaningful shader.
def create_url(layers):
    layer_config_list = []
    for layer in layers:
        layer_config = {
            'name': layer['name'],
            'source': 'precomputed://' + layer['path'],
            'type': 'image',
            'shader': """
void main() {
    emitRGB(vec3((float(getDataValue(0).value) - 140.0) / 140.0,
                 (float(getDataValue(1).value) - 140.0) / 140.0,
                 (float(getDataValue(2).value) - 140.0) / 140.0));
}
""",
        }
    layer_config_list.append(layer_config)
    config = {
        'layers': layer_config_list,
        'layout': '4panel'
    }
    config_str = json.dumps(config, ensure_ascii=True)
    config_data = parse.quote(config_str)
    return '%s/#!%s' % (CLOUD_VIEWER_IP, config_data)
