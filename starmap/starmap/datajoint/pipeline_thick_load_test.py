"""Load a test set of data for the STARmap pipeline."""

import argparse
import logging

import pipeline_thick


def main():
    """Run setup and call the loading function."""
    args = setup()
    load(args.collection_name, args.collection_description, args.num_rounds, args.num_fovs)


def setup():
    """Set up logging and read command line arguments."""
    log_format = '%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s'
    logging.basicConfig(format=log_format,
                        datefmt='%Y%m%d %H%M%S',
                        level=logging.INFO)
    parser = argparse.ArgumentParser(description='Load test data for DataJoint pipeline')
    group = parser.add_argument_group('Required named arguments')
    group.add_argument('--collection_name', type=str, required=True,
                       help='Name of the collection of images')
    group.add_argument('--collection_description', type=str, required=True,
                       help='Description of the image collection.')
    group.add_argument('--num_rounds', type=int, required=True,
                       help='Number of imaging rounds that were acquired.')
    group.add_argument('--num_fovs', type=int, required=True,
                       help='Number of fields of view that were acquired.')
    return parser.parse_args()


def load(collection_name, collection_description, num_rounds, num_fovs):
    """Load a test set of data."""
    coll = {'collection_name': collection_name,
            'collection_description': collection_description,
            'collection_complete': False}
    prefix_base = f'gs://starmap-dev/data/raw/{collection_name}/{collection_name}'

    img_coll = pipeline_thick.ImageCollection()
    acq_round = pipeline_thick.AcquisitionRound()
    params = pipeline_thick.Parameters()

    with img_coll.connection.transaction:  # Commit in a transaction: all-or-nothing.
        img_coll.insert1(coll)
        params.insert1({'param_group_name': 'dev',
                        'worker_tmp_dir': '/work',
                        'output_data_dir': 'gs://starmap-dev/data'})
        params.insert1({'param_group_name': 'prod',
                        'worker_tmp_dir': '/work',
                        'output_data_dir': 'gs://starmap-prod/data'})

        for rnd in range(num_rounds):
            prefix = prefix_base + f'_{rnd}' if rnd else prefix_base
            rnd_data = {
                'collection_name': collection_name,
                'round': rnd,
                'round_done_filename': prefix+'.done',
                'terastitcher_xml_filename': prefix+'.xml',
            }

            fov_data = [{'collection_name': collection_name,
                         'round': rnd,
                         'fov': fov,
                         'fov_filename': prefix + f'_F{fov:02}.ims'}
                        for fov in range(num_fovs)]
            acq_round.insert1(rnd_data)
            acq_round.Fov().insert(fov_data)


if __name__ == '__main__':
    main()
