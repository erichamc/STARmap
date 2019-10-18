import argparse
import logging
import yaml

def parse_args(description, flatten=False):
    parser = argparse.ArgumentParser(description='Common pipeline arguments')

    group = parser.add_argument_group('STARmap required arguments')
    group.add_argument('--param_file', type=str, help='Pipeline parameter file', required=True)
    group.add_argument('--fov_list', nargs='+', type=int, required=True)

    args, unknown_args = parser.parse_known_args()

    with open(args.param_file) as f:
        yaml_params = yaml.safe_load(f)

    fov_param_names = {'raw_file_list', 'deconv_file_list'}

    fov_param_list = []
    for fov in args.fov_list:
        fov_params = {'fov': fov}
        dict_fmt = dict(yaml_params, **{'fov': fov})
        for name in fov_param_names:
            fov_params[name] = [e.format_map(dict_fmt) for e in yaml_params[name]]
        fov_param_list.append(fov_params)

    global_params = {}
    for field, value in yaml_params.items():
        if field in fov_param_names:
            continue
        elif field.endswith('file_list'):
            global_params[field] = [e.format_map(yaml_params) for e in value]
        elif field.endswith('_file'):
            global_params[field] = value.format_map(yaml_params)
        else:
            global_params[field] = value

    return global_params, fov_param_list, unknown_args