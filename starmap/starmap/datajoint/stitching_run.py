import argparse
import logging
import time

import stitching_pipeline

def load():
    collection = {'collection_name': '20190716_ofc36_thinsection'}
    restrict = 'collection_name = "%s"' % collection['collection_name']
    query = stitching_pipeline.ImageCollection & restrict

    try:
        collection_id = query.fetch1('collection_id')
    except:
        stitching_pipeline.ImageCollection.insert1(collection)
        collection_id = query.fetch1('collection_id')

    for rnd in range(1):
        prefix = '/mnt/ssd/data/raw/20190716_ofc36_thinsection/20190716_ofc36_thinsection'
        if rnd:
            prefix += '_{rnd}'
                
        rnd_data = {
            'collection_id': collection_id,
            'round': rnd, 
            'done_filename': prefix+'.done',
            'terastitcher_xml_filename': prefix+'.xml',
        }

        fov_data = [{'collection_id': collection_id, 
                     'round': rnd, 
                     'fov': fov, 
                     'raw_filename': prefix + f'_F{fov:02}.ims'} 
                    for fov in range(12)]
        connection = stitching_pipeline.AcquisitionRound.connection
        with connection.transaction:
            stitching_pipeline.AcquisitionRound.insert1(rnd_data)
            stitching_pipeline.AcquisitionRound.Fov.insert(fov_data)

def populate(reserve_jobs):
    while True:
        logging.info('Starting a rnd of population')
        stitching_pipeline.StitchedImage.populate(reserve_jobs=reserve_jobs)
        time.sleep(60)

if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y%m%d %H%M%S',
                        level=logging.INFO)

    parser = argparse.ArgumentParser(description='Run DataJoint Stitching Pipeline')
    group = parser.add_argument_group('Required named arguments')
    group.add_argument('--reserve_jobs', default=False, action='store_true', 
                       help='Each task will be reserved exclusively for the worker -- use this flag in distributed settings.')
    args = parser.parse_args()

    populate(reserve_jobs=args.reserve_jobs)
    