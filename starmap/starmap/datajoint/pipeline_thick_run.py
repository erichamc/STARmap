"""Run the STARmap pipeline."""

import argparse
import logging
import time

import pipeline_thick

def main():
    """Run basic setup and then start looping over tasks."""
    args = setup()
    while True:
        loop()
        time.sleep(args.loop_pause_sec)

def setup():
    """Setup logging and parse command-line arguments."""
    log_fmt = '%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s'
    logging.basicConfig(format=log_fmt,
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)

    parser = argparse.ArgumentParser(description='Run DataJoint Stitching Pipeline')
    group = parser.add_argument_group('Required named arguments')
    group.add_argument('--loop_pause_sec', type=int, default=10, required=True,
                       help='Time to wait before checking for new work.')
    return parser.parse_args()


def loop():
    """A single pass over the pipeline to run currently available work."""
    logging.info('Start of populate loop')
    pipeline_thick.StitchedRound().populate(reserve_jobs=True)


if __name__ == '__main__':
    main()
