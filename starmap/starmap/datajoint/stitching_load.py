import argparse
import logging
import time

import stitching_pipeline


def load(collection_name):
    restrict = {'collection_name': collection_name}
    query = stitching_pipeline.ImageCollection & restrict

    try:
        collection_id = query.fetch1('collection_id')
    except:
        stitching_pipeline.ImageCollection().insert1(restrict)
        collection_id = query.fetch1('collection_id')

    prefix_base = f'gs://starmap-dev/data/raw/{collection_name}/{collection_name}'
    acq_round = stitching_pipeline.AcquisitionRound()
    for rnd in range(1):
        prefix = prefix_base + f'_{rnd}' if rnd else prefix_base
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
        with acq_round.connection.transaction:
            acq_round.insert1(rnd_data)
            acq_round.Fov().insert(fov_data)

def populate(reserve_jobs):
    while True:
        logging.info('Starting a rnd of population')
        stitching_pipeline.StitchedImage().populate(reserve_jobs=reserve_jobs)
        time.sleep(10)

if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y%m%d %H%M%S',
                        level=logging.INFO)
    parser = argparse.ArgumentParser(description='Load raw data details into DataJoint Stitching Pipeline')
    group = parser.add_argument_group('Required named arguments')
    group.add_argument('--collection_name', type=str, required=True, help='Name of the collection of images')
    args = parser.parse_args()
    load(args.name)