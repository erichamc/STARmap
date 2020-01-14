"""Runs the stitching bash script."""

import logging
import os
import subprocess

STITCH_BIN = 'stitch.sh'


def terastitch(xml_filename, dapi_channel, output_subdir, params=None):
    """Run Terastitcher using the XML data describing the data location and row/col layout."""
    logging.info('Stitching')
    if params is None:
        params = {}
    dir_path = os.path.dirname(os.path.realpath(__file__))
    stitch_bin = os.path.join(dir_path, 'stitch.sh')

    stitch_param_dict = {
        'sH': params.get('stitching_displacement_x'),
        'sV': params.get('stitching_displacement_y'),
        'sD': params.get('stitching_displacement_z'),
    }
    stitch_param_str = ' '.join(f'--{k}={v}' for k, v in stitch_param_dict.items() if v is not None)

    cmd = [stitch_bin, xml_filename, str(dapi_channel), stitch_param_str, output_subdir]
    for output_line in execute(cmd):
        print(output_line, end="")


def execute(cmd):
    """Runs a command and simultaneously captures and provides the command's output."""
    popen = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    for stdout_line in iter(popen.stdout.readline, ""):
        yield stdout_line
    popen.stdout.close()
    return_code = popen.wait()
    logging.info('Return code is %d', return_code)
    if return_code:
        raise subprocess.CalledProcessError(return_code, cmd)
