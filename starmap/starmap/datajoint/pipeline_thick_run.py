"""Run the STARmap pipeline."""

import argparse
import logging
import time

import pipeline_thick

MAX_CALLS = 2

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
    parser.add_argument('--loop_pause_sec', type=int, default=10,
                        help='Time to wait before checking for new work.')
    return parser.parse_args()


def loop():
    """A single pass over the pipeline to run currently available work."""
    logging.info('Start of populate loop')
    pipeline_thick.StitchedRound().populate(reserve_jobs=True, max_calls=MAX_CALLS)
    pipeline_thick.CloudVolumeFov().populate(reserve_jobs=True, max_calls=MAX_CALLS)
    pipeline_thick.CloudVolumeStitchedRound().populate(reserve_jobs=True, max_calls=MAX_CALLS)


if __name__ == '__main__':
    main()
