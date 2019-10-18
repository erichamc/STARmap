import logging
import time

import pipeline

def main():
    reserve_jobs = False  # TODO: parameterize
    while True:
        logging.info('Starting a round of population')
        pipeline.DeconvolvedData.populate(reserve_jobs=reserve_jobs)
        pipeline.RegisteredImages.populate(reserve_jobs=reserve_jobs)
        pipeline.Features.populate(reserve_jobs=reserve_jobs)
        time.sleep(60)

if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y%m%d %H%M%S',
                        level=logging.INFO)
    main()