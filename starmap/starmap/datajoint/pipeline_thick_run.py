"""Run the STARmap pipeline."""

import argparse
import logging
import time

import pipeline_thick


def main():
    """Run basic setup and then start looping over tasks."""
    args = setup()
    if args.loop:
        while True:
            loop(reserve_jobs=True, max_calls=args.max_calls)
            time.sleep(args.loop_pause_sec)
    else:
        loop(reserve_jobs=False, max_calls=args.max_calls)


def setup():
    """Setup logging and parse command-line arguments."""
    log_fmt = '%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)s:%(lineno)s %(message)s'
    logging.basicConfig(format=log_fmt, datefmt='%Y-%m-%d %H:%M:%S', level=logging.INFO)

    parser = argparse.ArgumentParser(description='Run DataJoint Stitching Pipeline')
    parser.add_argument('--loop_pause_sec', type=int, default=10, help='Time to wait before checking for new work.')
    parser.add_argument('--loop',
                        default=False,
                        action='store_true',
                        help='If true, continue looping to look for more data')
    parser.add_argument('--max_calls',
                        type=int,
                        default=None,
                        help='Maximum number of keys to process in each "populate" call')
    return parser.parse_args()


def loop(reserve_jobs, max_calls):
    """A single pass over the pipeline to run currently available work."""
    logging.info('Start of populate loop')

    #pipeline_thick.ImageCollectionMetadata().populate(reserve_jobs=reserve_jobs, max_calls=max_calls)
    pipeline_thick.StitchedRound().populate(reserve_jobs=reserve_jobs, max_calls=max_calls)
    #pipeline_thick.RegisteredRound().populate(reserve_jobs=reserve_jobs, max_calls=max_calls)
    #pipeline_thick.NucSeg().populate(reserve_jobs=reserve_jobs, max_calls=max_calls)
    #pipeline_thick.NucSegAna().populate(reserve_jobs=reserve_jobs, max_calls=max_calls)
    #pipeline_thick.CellBodySeg().populate(reserve_jobs=reserve_jobs, max_calls=max_calls)

    #pipeline_thick.CellBodySegAna().populate(reserve_jobs=reserve_jobs, max_calls=max_calls)
    #pipeline_thick.CellBodySegAnaViz().populate(reserve_jobs=reserve_jobs, max_calls=max_calls)

    #pipeline_thick.CloudVolumeFov().populate(reserve_jobs=reserve_jobs, max_calls=max_calls)


if __name__ == '__main__':
    main()
