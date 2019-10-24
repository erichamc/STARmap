import argparse
import logging
import time

from datajoint.errors import DataJointError

import stitching_pipeline


def load(collection_name, collection_description):
    coll = {'collection_name': collection_name,
            'collection_description': collection_description,
            'collection_complete': False}
    prefix_base = f'gs://starmap-dev/data/raw/{collection_name}/{collection_name}'
    
    img_coll = stitching_pipeline.ImageCollection()
    acq_round = stitching_pipeline.AcquisitionRound()
    params = stitching_pipeline.Parameters()
    
    with img_coll.connection.transaction:
        img_coll.insert1(coll)
        params.insert1({'param_group_name': 'dev',
                        'worker_tmp_dir': '/work',
                        'output_data_dir': 'gs://starmap-dev/data'})

        for rnd in range(5):
            prefix = prefix_base + f'_{rnd}' if rnd else prefix_base
            rnd_data = {
                'collection_name': collection_name,
                'round': rnd, 
                'done_filename': prefix+'.done',
                'terastitcher_xml_filename': prefix+'.xml',
            }

            fov_data = [{'collection_name': collection_name, 
                        'round': rnd, 
                        'fov': fov, 
                        'raw_filename': prefix + f'_F{fov:02}.ims'} 
                        for fov in range(12)]
            acq_round.insert1(rnd_data)
            acq_round.Fov().insert(fov_data)

if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y%m%d %H%M%S',
                        level=logging.INFO)
    parser = argparse.ArgumentParser(description='Load raw data details into DataJoint Stitching Pipeline')
    group = parser.add_argument_group('Required named arguments')
    group.add_argument('--collection_name', type=str, required=True, help='Name of the collection of images')
    args = parser.parse_args()
    load(args.collection_name, args.collection_name)