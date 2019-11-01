"""Run the STARmap pipeline."""

import argparse
import logging

import pipeline_thick

def main():
    """Run basic setup and then insert parameters from command-line."""
    args = setup()
    add_parameters(output_data_dir=args.output_data_dir,
                   viewer_ip=args.viewer_ip,
                   worker_tmp_dir=args.worker_tmp_dir)

def setup():
    """Setup logging and parse command-line arguments."""
    log_fmt = '%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s:%(lineno)s %(message)s'
    logging.basicConfig(format=log_fmt,
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)

    parser = argparse.ArgumentParser(description='Setup parameters to Environment pipeline table')
    group = parser.add_argument_group('Required named arguments')
    group.add_argument('--worker_tmp_dir', type=str, required=True,
                       help='Local directory on worker to use for temp space.')
    group.add_argument('--output_data_dir', type=str, required=True,
                       help='Top-level directory under which to store pipeline data.')
    group.add_argument('--viewer_ip', type=str, required=True,
                       help='IP address of cloud viewer server')

    return parser.parse_args()


def add_parameters(**kwargs):
    """Add key/value items to the Environment table."""
    pipeline_thick.Environment().insert(kwargs.items(), replace=True)


if __name__ == '__main__':
    main()
