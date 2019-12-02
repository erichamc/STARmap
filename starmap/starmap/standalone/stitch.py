"""Run stitching as a standalone script."""

import argparse
import logging
from starmap.common import stitching


def main():
    """Do basic setup and then run stitching."""
    args = setup()
    stitch(args.xml_input_filename, args.voxel_size_zyx_um, args.method, args.output_path, args.dataset_name,
           args.stitch_channel)


def setup():
    """Setup logging."""
    log_fmt = '%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)s:%(lineno)s %(message)s'
    logging.basicConfig(format=log_fmt, datefmt='%Y-%m-%d %H:%M:%S', level=logging.INFO)

    parser = argparse.ArgumentParser(description='Run Stitching')

    parser.add_argument('--xml_input_filename',
                        type=str,
                        required=True,
                        help='Location of terastitcher XML configuration file')

    parser.add_argument('--voxel_size_zyx_um',
                        type=float,
                        nargs=3,
                        required=True,
                        metavar=('Z', 'Y', 'X'),
                        help='Size of voxels in micros')

    parser.add_argument('--method',
                        type=str,
                        required=True,
                        choices=['terastitcher', 'crop'],
                        help='Algoriithm to use for stitching')

    parser.add_argument('--output_path',
                        type=str,
                        required=True,
                        help='Output location of cloud-volume containing stitched image')

    parser.add_argument('--dataset_name', type=str, required=True, help='Name of output cloud volume dataset')

    parser.add_argument('--stitch_channel',
                        type=int,
                        help='Channel number (zero-indexed) to use for stitching when --method=terastitcher')

    return parser.parse_args()


def stitch(xml_filename, voxel_size_zyx_um, method, output_path, dataset_name, stitch_channel):
    """Run stitching with hard-coded test parameters."""
    params = {'stitching_method': method}
    voxel_size_zyx_nm = list(map(lambda x: 1000 * x, voxel_size_zyx_um))
    stitching.run(xml_filename, stitch_channel, voxel_size_zyx_nm, output_path, dataset_name, params)


if __name__ == '__main__':
    main()
