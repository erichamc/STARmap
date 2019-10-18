import logging
import time

import stitching_pipeline

def main(reserve_jobs):
    while True:
        logging.info('Starting a round of population')
        stitching_pipeline.StitchedImage.populate(reserve_jobs=reserve_jobs)
        time.sleep(60)

if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y%m%d %H%M%S',
                        level=logging.INFO)
    main(reserve_jobs=False)