import argparse
import logging
import time

import stitching_pipeline

def populate(loop_pause_sec):
    while True:
        logging.info('Start of populate loop')
        stitching_pipeline.StitchedImage().populate(reserve_jobs=True)
        time.sleep(loop_pause_sec)

if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)

    parser = argparse.ArgumentParser(description='Run DataJoint Stitching Pipeline')
    group = parser.add_argument_group('Required named arguments')
    group.add_argument('--loop_pause_sec', type=int, default=60, required=True,
                       help='Time to wait before checking for new work.')
    args = parser.parse_args()
    populate(args.loop_pause_sec)
    