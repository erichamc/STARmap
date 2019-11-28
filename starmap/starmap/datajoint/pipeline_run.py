"""Run the STARmap pipeline."""

import argparse
import logging
import os
import time


def main():
    """Run basic setup and then start looping over tasks."""
    assert os.environ['DJ_DB_PREFIX'] != 'test', 'Environment is setup for testing, not development or prod'
    args = setup()
    if args.loop:
        while True:
            loop(pipeline=args.pipeline, max_calls=args.max_calls, reserve_jobs=True)
            time.sleep(args.loop_pause_sec)
    else:
        loop(pipeline=args.pipeline, max_calls=args.max_calls, reserve_jobs=False)


def setup():
    """Setup logging and parse command-line arguments."""
    log_fmt = '%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)s:%(lineno)s %(message)s'
    logging.basicConfig(format=log_fmt, datefmt='%Y-%m-%d %H:%M:%S', level=logging.INFO)

    parser = argparse.ArgumentParser(description='Run DataJoint Stitching Pipeline')
    parser.add_argument('--pipeline',
                        type=str,
                        required=True,
                        help='Name of pipeline to execute',
                        choices=['thin', 'thick'])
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


def loop(pipeline, max_calls, reserve_jobs):
    """A single pass over the pipeline to run currently available work."""
    logging.info('Start of populate loop')

    if pipeline == 'thick':
        import pipeline_thick  # pylint: disable=import-outside-toplevel
        tables = pipeline_thick.TABLES_TO_POPULATE
    elif pipeline == 'thin':
        import pipeline_thin  # pylint: disable=import-outside-toplevel
        tables = pipeline_thin.TABLES_TO_POPULATE

    for table in tables:
        logging.info('Populating table %s', table.full_table_name)
        table().populate(reserve_jobs=reserve_jobs, max_calls=max_calls)


if __name__ == '__main__':
    main()
