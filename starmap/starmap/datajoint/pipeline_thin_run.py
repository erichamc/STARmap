"""Run the StarMap thin-section pipeline."""

import logging
import time

import pipeline_thin


def main():
    """Setup logging and run loop over pipeline tasks."""
    log_fmt = '%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s:%(lineno)s %(message)s'
    logging.basicConfig(format=log_fmt,
                        datefmt='%Y-%m-%d %H%:M%:S',
                        level=logging.INFO)
    reserve_jobs = True
    while True:
        logging.info('Starting a round of population')
        pipeline_thin.DeconvolvedData().populate(reserve_jobs=reserve_jobs)
        pipeline_thin.RegisteredImages().populate(reserve_jobs=reserve_jobs)
        pipeline_thin.Features().populate(reserve_jobs=reserve_jobs)
        time.sleep(10)


if __name__ == '__main__':
    main()
