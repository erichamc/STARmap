"""Run of thick pipeline on 20191104OFC5s1."""
import argparse

import dask
import numpy as np

from sqlalchemy import create_engine
from starmap2 import thick_pipeline
from starmap2.pipeline_utils import session_scope

# Parameters
name = '20191104OFC5s1'
raw_data_dir = '/media/ssd/data/raw/20191104OFC5s1'
round_prefixes = [
    '2020-02-18_23.07.42_20191104OFC5s1_DAPI_RFP',
    '2020-02-19_04.41.21_20191104OFC5s1',
]
stitch_params = {'algorithm': 'single_fov', 'fov': 5}
register_params = {'round_base': 0, 'stain_base': 'DAPI', 'upsample_factor': 1, 'depth_xy': 512}
nucleus_detect_params = {
    'round_base': 0,
    'stain_base': 'DAPI',
    'filter_size': 1,
    'gaussian_sigma': None,
    'clip_sigma': (4, 4),
    'hysteresis_sigma': (1, 3),
    'fill_volume': 6 * 6 * 6,
    'depth': (0, 8, 8),
}
nucleus_segment_params = {'maxima_method': 'region_max', 'maxima_footprint': 4, 'watershed_connectivity': 4}
cell_body_segment_params = {
    'footprint': np.ones((1, 2, 2), dtype=np.bool),
    'iterations': 2,
}
analyze_params = {}


def main(db_url, do_stitch):
    # Connect to database and run pipeline
    db_engine = create_engine(db_url)
    with session_scope(db_engine) as db_session:
        mdata = thick_pipeline.ThickMetadata(db_session)
        if do_stitch:
            run_stitch(mdata)
        run_after_stitch(mdata)


def run_stitch(mdata):
    acq = mdata.acquisition_create(name, raw_data_dir)
    for rnd, prefix in enumerate(round_prefixes):
        mdata.acquisition_round_add_prefix(acq, rnd, prefix)

    # Stitch tasks need to be completed first, as the stitch libraries are setup to NOT return input to later
    # stages in the pipeline (because of terastitcher...)
    stitch = mdata.stitch_get_or_create(acq, **stitch_params)
    stitch_tasks = []
    for acq_rnd in acq.rounds:
        stitch_round = mdata.stitch_round_get_or_create(stitch, acq_rnd.rnd)
        task = thick_pipeline.stitch_round_run(stitch_round, overwrite=True)
        stitch_tasks.append(task)
    dask.compute(stitch_tasks)


def run_after_stitch(mdata):
    acq = mdata.acquisition_get(name)
    stitch = mdata.stitch_get_or_create(acq, **stitch_params)
    register = mdata.register_get_or_create(stitch, **register_params)
    nucleus_detect = mdata.nucleus_detect_get_or_create(register, **nucleus_detect_params)
    nucleus_segment = mdata.nucleus_segment_get_or_create(nucleus_detect, **nucleus_segment_params)
    cell_body_segment = mdata.cell_body_segment_get_or_create(nucleus_segment, **cell_body_segment_params)
    analyze = mdata.analyze_get_or_create(cell_body_segment, **analyze_params)

    _, tasks = thick_pipeline.process_stitch_to_analyze(analyze, overwrite=True)
    dask.compute(tasks)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--db_url', help='Database url, e.g. mysql+pymysql://<user>:<pwd>@<host>/<db>')
    parser.add_argument('--stitch', action='store_true')
    args = parser.parse_args()
    main(args.db_url, args.stitch)
