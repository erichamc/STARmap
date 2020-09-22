"""Tests for thick_pipeline_test.py"""
import os
import pathlib
import shutil
import uuid

import dask
import dask.array as da
import numpy as np
import pytest
from trackpy import artificial
import xarray as xr

from starmap import constants
from starmap import storage
from starmap import thick_models

TESTDATA = pathlib.Path(__file__).parent / 'testdata'
TESTDATA_BIG = pathlib.Path(__file__).parent / 'testdata.big' / 'models_test'
CHUNKS = (128, 512, 512)


@pytest.fixture(name='models')
def fixture_models(tmp_path):
    prefix = os.environ['STARMAP_DB_PREFIX'] + '_test_' + uuid.uuid4().hex[:16]
    dirs = {constants.PROCESSED: str(tmp_path / 'processed'), constants.VIZ: str(tmp_path / 'viz')}
    schema, models = thick_models.get_schema_and_models_from_args(prefix, dirs)
    yield models
    schema.drop(force=True)


@pytest.mark.db
def test_thick_pipeline_after_stitch(models, testqueue, tmp_path):
    acq_name = 'thickpline'
    acq_path = tmp_path / 'raw' / acq_name
    acq_path.mkdir(parents=True)

    json_file = TESTDATA / 'thickpline_test_config.json'
    shutil.copy(json_file, acq_path)
    done_file = (acq_path / 'thickpline_test.done')

    prefixes = [acq_path / 'round_0', acq_path / 'round_1']

    # Insert acquisition into database.
    models.AcquisitionDoneFile.insert1(dict(acquisition_name=acq_name, acquisition_done_file=str(done_file)))
    models.Acquisition.populate()

    # Set parameters for each pipeline stage
    models.TiffStackParams().insert1(dict(tiff_stack_params_name='no-correction'))
    models.StitchParams.insert1(dict(stitch_params_name='adjacent', algorithm='adjacent', chunks=CHUNKS))
    models.RegisterParams.insert1(
        dict(register_params_name='r0-DAPI-up1-d4', round_base=0, stain_base='DAPI', upsample_factor=1,
             depth=(0, 4, 4)))
    models.NucleusSegmentParams.insert1(
        dict(nucleus_segment_params_name='cellpose-50',
             nucleus_round_base=0,
             nucleus_stain_base='DAPI',
             model_type='cyto',
             diameter=50,
             depth=(0, 0, 0),
             gpu=1,
             net_avg=0,
             tile=0,
             cellprob_threshold=0))
    # TODO: Get a test set with RNA stain.
    models.CellSegmentParams.insert1(
        dict(cell_segment_params_name='cellpose-50',
             cell_round_base=0,
             cell_stain_base='DAPI',
             model_type='cyto',
             diameter=50,
             depth=(0, 0, 0),
             gpu=1,
             net_avg=0,
             tile=0,
             cellprob_threshold=0))
    models.AnalyzeParams.insert1(dict(analyze_params_name='none'))

    # Insert a set of desired processing parameters for this acquisition.
    params = {
        'params_name': 'test-params',
        'tiff_stack_params_name': 'no-correction',
        'stitch_params_name': 'adjacent',
        'register_params_name': 'r0-DAPI-up1-d4',
        'nucleus_segment_params_name': 'cellpose-50',
        'cell_segment_params_name': 'cellpose-50',
        'analyze_params_name': 'none',
    }
    models.Params.insert1(params)
    models.Processing.insert1({'acquisition_name': acq_name, 'params_name': 'test-params'})

    # Create the fake data.
    data_stitch = create_dataset()

    # Populate the expected per-round processings.  (This does not do any calculations.)
    models.TiffStack().populate()
    models.Stitch.populate()

    tiff_stack = dict(acquisition_name=acq_name, tiff_stack_params_name='no-correction')
    stitch = {**tiff_stack, 'stitch_params_name': 'adjacent'}

    acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': acq_name}
    for acq_round in acq_rounds.fetch('KEY'):
        # Acquisition round inserted.
        rnd = acq_round['acquisition_round']
        models.AcquisitionRoundPrefix.insert1({
            **acq_round, 'acquisition_round_prefix': str(prefixes[rnd]),
            'acquisition_round_stitch_params': [],
            'acquisition_round_metadata': 0
        })

        tiff_stack_round_key = {**tiff_stack, 'acquisition_round': rnd, 'tiff_stack_round_path': 'NOT_SET'}
        models.TiffStackRound().insert1(tiff_stack_round_key, allow_direct_insert=True)

        # Stitch is fake data from above.
        stitch_path = str(tmp_path / 'stitch' / str(rnd))
        stitch_round_key = {**stitch, 'acquisition_round': rnd, 'stitch_round_path': stitch_path}
        models.StitchRound.insert1(stitch_round_key, allow_direct_insert=True)
        dask.compute(storage.write_array(data_stitch[rnd], stitch_path))

    models.StitchRoundViz.populate()
    testqueue.check_and_purge(2)
    models.Register.populate()
    testqueue.check_and_purge(2)
    models.NucleusSegment.populate()
    testqueue.check_and_purge(1)
    models.CellSegment.populate()
    testqueue.check_and_purge(1)
    models.Analyze.populate()

    reg_path = (models.Register & params).fetch1('register_path')
    reg_arr = storage.read_array(reg_path)
    assert reg_arr.shape == (2, 2, 50, 50, 50)

    # pylint: disable=no-member
    reg_viz_path = (models.Register & params).fetch1('register_viz_path')
    for rnd in [0, 1]:
        reg_viz_arr = storage.read_cloudvolume(reg_viz_path, rnd)
        assert reg_viz_arr.shape == (50, 50, 50, 2), 'round %d' % rnd

    nuc_seg_path, nuc_seg_viz_path = (models.NucleusSegment & params).fetch1('nucleus_segment_path',
                                                                             'nucleus_segment_viz_path')
    nuc_seg_arr = storage.read_array(nuc_seg_path)
    assert nuc_seg_arr.shape == (50, 50, 50)
    nuc_seg_viz_arr = storage.read_cloudvolume(nuc_seg_viz_path, rnd=0)
    assert nuc_seg_viz_arr.shape == (50, 50, 50, 1)

    cell_seg_path, cell_seg_viz_path = (models.CellSegment & params).fetch1('cell_segment_path',
                                                                            'cell_segment_viz_path')
    cell_seg_arr = storage.read_array(cell_seg_path)
    assert cell_seg_arr.shape == (50, 50, 50)
    cell_seg_viz_arr = storage.read_cloudvolume(cell_seg_viz_path, rnd=0)
    assert cell_seg_viz_arr.shape == (50, 50, 50, 1)

    ana_path = (models.Analyze & params).fetch1('analyze_path')
    df_names = ['signal_nucleus', 'signal_cell_body', 'stats_nucleus', 'stats_cell_body']
    df_tasks = [storage.read_df(ana_path, name) for name in df_names]
    df_nucleus, df_cell_body, df_nucleus_loc, df_cell_body_loc = dask.compute(df_tasks)[0]

    print(df_nucleus_loc.shape, df_cell_body_loc.shape)

    assert df_nucleus.shape == (52, 4)
    assert df_nucleus_loc.shape == (13, 5)
    assert df_cell_body.shape == (52, 4)
    assert df_cell_body_loc.shape == (13, 1)


def create_dataset():
    shape = (50, 50, 50)
    pos = [(25, 25, 25)]

    data00 = artificial.draw_spots(shape, pos, size=3, bitdepth=12)
    data01 = artificial.draw_spots(shape, pos, size=5, bitdepth=12)

    data10 = artificial.draw_spots(shape, pos, size=3, bitdepth=12)
    data11 = artificial.draw_spots(shape, pos, size=5, bitdepth=12)

    def make_arr(d_list, rnd):
        data = da.from_array(np.stack(d_list))
        dims = ['channel', 'z', 'y', 'x']
        processing = [{'unittest': 'thick_models_test'}]
        arr = xr.DataArray(data,
                           dims=dims,
                           coords={
                               'channel': range(2),
                               'encoding': ('channel', ['DAPI', 'other'])
                           },
                           name='image',
                           attrs={
                               'resolution': [1, 1, 1],
                               'processing': processing
                           })
        return arr.expand_dims({'round': [rnd]})

    return make_arr([data00, data01], 0), make_arr([data10, data11], 1)


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow
def test_thick_pipeline_stitch(models, testqueue):
    acq_name = 'testacq'
    prefix = 'testacq_round0_2020-02-03_14.16.23'
    done_file = TESTDATA_BIG / acq_name / (prefix + '.done')

    # Insert a set of desired processing parameters
    models.TiffStackParams().insert1(dict(tiff_stack_params_name='no-correction'))
    models.StitchParams().insert1(
        dict(stitch_params_name='tstitch', algorithm='terastitch', stitch_channel=0, chunks=CHUNKS, use_gpu=True))

    params = {
        'params_name': 'test-params',
        'tiff_stack_params_name': 'no-correction',
        'stitch_params_name': 'tstitch',
    }
    models.Params.insert1(params)

    # Insert the acquisition done file.

    models.AcquisitionDoneFile().insert1(dict(acquisition_name=acq_name, acquisition_done_file=str(done_file)))
    models.Acquisition().populate()
    models.AcquisitionRoundPrefix().add_round(acq_name, 0, prefix)

    models.Processing.insert1({'acquisition_name': acq_name, 'params_name': 'test-params'})

    models.TiffStack().populate()
    models.TiffStackRound().populate()

    models.Stitch().populate()
    models.StitchRound().populate()

    stitch_path = (models.StitchRound & params).fetch1('stitch_round_path')
    stitch_arr = storage.read_array(stitch_path)
    assert stitch_arr.shape == (1, 2, 55, 3973, 3964)

    models.StitchRoundViz().populate()
    testqueue.check_and_purge(2)
