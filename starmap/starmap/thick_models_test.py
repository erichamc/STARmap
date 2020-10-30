"""Tests for thick_pipeline_test.py"""
import pathlib
import shutil
import uuid

import dask
import dask.array as da
import numpy as np
import pytest
from trackpy import artificial
import xarray as xr

from starmap import io
from starmap import io_lib
from starmap import storage

TESTDATA = pathlib.Path(__file__).parent / 'testdata'
TESTDATA_BIG = pathlib.Path(__file__).parent / 'testdata.big'
CHUNKS = (128, 512, 512)
VIEWER_LINK = 'http://testviewer.science'


@pytest.fixture(autouse=True)
def viewer(monkeypatch):
    monkeypatch.setenv('STARMAP_VIEWER', VIEWER_LINK)


@pytest.fixture(name='models')
def fixture_models(tmp_path, monkeypatch):
    monkeypatch.setenv('STARMAP_PROCESSED_DATA_PATH', str(tmp_path / 'processed'))
    monkeypatch.setenv('STARMAP_VIZ_DATA_PATH', str(tmp_path / 'viz'))
    monkeypatch.setenv('STARMAP_DB_PREFIX', 'dev_test' + uuid.uuid4().hex[:16])
    from starmap import thick_models
    schema, models = thick_models.get_schema_and_models()
    yield models
    schema.drop(force=True)


def setup_fake_acq(models, tmp_path):
    """Insert metadata for a fake acquisition."""
    acq_name = 'thinpline'
    acq_path = tmp_path / acq_name
    acq_path.mkdir()
    json_file = TESTDATA / 'thinpline_test_config.json'
    shutil.copy(json_file, acq_path)
    done_file = str(acq_path / 'thinpline_test.done')
    models.AcquisitionDoneFile.insert1(dict(acquisition_name=acq_name, acquisition_done_file=done_file))
    models.Acquisition.populate()
    return {'acquisition_name': acq_name}


def setup_fake_stitch_spec(models):
    """Insert metadata for fake pipeline processing up to stitching. Insert fake data in place of stitched data."""
    tiff_stack_params_name = {'tiff_stack_params_name': 'no-correction'}
    preprocess_params_name = {'preprocess_params_name': 'passthrough'}
    stitch_params_name = {'stitch_params_name': 'adjacent'}

    models.TiffStackParams().insert1(tiff_stack_params_name)
    models.PreprocessParams().insert1(preprocess_params_name)
    models.StitchParams.insert1({**stitch_params_name, 'algorithm': 'adjacent', 'chunks': CHUNKS})

    return {**tiff_stack_params_name, **preprocess_params_name, **stitch_params_name}


def setup_fake_stitch_data(spec_acq, spec, models, tmp_path):
    # Keys for the fake data
    tiff_stack = {**spec_acq, 'tiff_stack_params_name': spec['tiff_stack_params_name']}
    preprocess = {**tiff_stack, 'preprocess_params_name': 'passthrough'}
    stitch = {**preprocess, 'stitch_params_name': 'adjacent'}

    data_stitch = create_dataset()

    models.TiffStack().populate()
    models.Preprocess().populate()
    models.Stitch.populate()

    acq_rounds = models.Acquisition.AcquisitionRound() & spec_acq
    for acq_round in acq_rounds.fetch('KEY'):
        rnd = acq_round['acquisition_round']

        prefix = str(tmp_path / f'round_{rnd}')
        models.AcquisitionRoundPrefix.insert1({**acq_round, 'acquisition_round_prefix': prefix})

        md_key = {**acq_round, 'acquisition_round_stitch_params': [], 'acquisition_round_metadata': 0}
        models.AcquisitionRoundMetadata.insert1(md_key, allow_direct_insert=True)

        tiff_stack_round_key = {**tiff_stack, 'acquisition_round': rnd, 'tiff_stack_round_path': 'NOT_SET'}
        models.TiffStackRound().insert1(tiff_stack_round_key, allow_direct_insert=True)

        preprocess_round_key = {**preprocess, 'acquisition_round': rnd, 'preprocess_round_path': 'NOT_SET'}
        models.PreprocessRound().insert1(preprocess_round_key, allow_direct_insert=True)

        path_stitch = str(tmp_path / 'stitch' / str(rnd))
        stitch_round_key = {
            **stitch, 'acquisition_round': rnd,
            'stitch_round_path': path_stitch,
            'stitch_round_solutions_path': ''
        }
        models.StitchRound.insert1(stitch_round_key, allow_direct_insert=True)

        dask.compute(storage.write_array(data_stitch.sel(round=[rnd]), path_stitch))

    models.StitchDone().populate()


def setup_test_pipeline_spec(models):
    models.RegisterCalcStainParams.insert1(
        dict(register_calc_stain_params_name='stain-r0-DAPI-up1',
             register_calc_stain_round_base=0,
             register_calc_stain_base='DAPI',
             register_calc_stain_upsample_factor=1))
    models.RegisterCalcCombParams.insert1(
        dict(register_calc_comb_params_name='comb-c0-up1',
             register_calc_comb_channel_base=0,
             register_calc_comb_upsample_factor=1))
    models.RegisterFullParams.insert1(dict(register_full_params_name='nosmooth', register_full_smoothing_factor=None))
    models.RegisterShiftParams.insert1(
        dict(register_shift_params_name='d4-o1', register_shift_depth=(0, 4, 4), register_shift_interpolation_order=1))
    models.NormalizeParams.insert1(dict(normalize_params_name='norm1', normalize_channel_base=1))
    models.FeaturizeParams.insert1(
        dict(featurize_params_name='r0-3/5/5',
             featurize_round_base=0,
             featurize_depth=(0, 10, 10),
             featurize_minmass=100,
             featurize_diameter=(3, 5, 5),
             featurize_separation=(3, 5, 5),
             featurize_crop=[1, 3, 3]))
    models.NucleusSegmentParams.insert1(
        dict(nucleus_segment_params_name='cellpose-50',
             nucleus_round_base=0,
             nucleus_stain_base='DAPI',
             model_type='cyto',
             diameter=50,
             depth=(0, 0, 0),
             gpu=1,
             net_avg=0,
             augment=0,
             tile=0,
             cellprob_threshold=0))
    models.CellSegmentParams.insert1(
        dict(cell_segment_params_name='cellpose-50',
             cell_round_base=2,
             cell_stain_base='RNA',
             model_type='cyto',
             diameter=50,
             depth=(0, 0, 0),
             gpu=1,
             net_avg=0,
             augment=0,
             tile=0,
             cellprob_threshold=0))
    models.CellExpandParams.insert1(dict(cell_expand_params_name='133-3', footprint=(1, 3, 3), iterations=3))
    models.AnalyzeParams.insert1(dict(analyze_params_name='none'))
    return dict(register_calc_stain_params_name='stain-r0-DAPI-up1',
                register_calc_comb_params_name='comb-c0-up1',
                register_full_params_name='nosmooth',
                register_shift_params_name='d4-o1',
                normalize_params_name='norm1',
                featurize_params_name='r0-3/5/5',
                nucleus_segment_params_name='cellpose-50',
                cell_segment_params_name='cellpose-50',
                cell_expand_params_name='133-3',
                analyze_params_name='none')


@pytest.mark.db
def test_combinatorial_after_stitch(models, tmp_path, testqueue):
    # Setup the parameters for the pipeline
    spec_acq = setup_fake_acq(models, tmp_path)
    spec_init = setup_fake_stitch_spec(models)
    spec_pipeline = setup_test_pipeline_spec(models)

    # Insert full pipeline specification and use it to setup processing metadata.
    spec_name = {'specification_params_name': 'test-params'}
    spec = {**spec_name, **spec_init, **spec_pipeline}
    models.Specification.insert1(spec)
    proc = {**spec_acq, **spec_name}
    models.Processing.insert1(proc)

    # Insert fake metadata and data for everything up to stitch.
    setup_fake_stitch_data(spec_acq, spec_init, models, tmp_path)

    num_rounds = len(models.Acquisition.AcquisitionRound())

    # Run the registration
    models.RegisterCalcStain().populate()
    assert len(models.RegisterCalcStain()) == 1

    models.RegisterCalcStainRound().populate()
    assert len(models.RegisterCalcStainRound()) == num_rounds
    for rnd in range(num_rounds):
        query = (models.RegisterCalcStainRound & proc & {'acquisition_round': rnd})
        path = query.fetch1('register_calc_stain_round_path')
        assert_shape(path, (5, 1, 1, 1, 5))

    models.RegisterCalcComb().populate()
    assert len(models.RegisterCalcComb()) == 1
    path = (models.RegisterCalcComb & proc).fetch1('register_calc_comb_path')
    assert_shape(path, (2, 4, 1, 1, 1, 3, 5))

    models.RegisterFull().populate()
    assert len(models.RegisterFull()) == 1

    models.RegisterFullRound().populate()
    assert len(models.RegisterFullRound()) == num_rounds
    for rnd in range(num_rounds):
        query = (models.RegisterFullRound & proc & {'acquisition_round': rnd})
        path = query.fetch1('register_full_round_path')
        assert_shape(path, (5, 1, 1, 1, 5))

    models.RegisterShift().populate()
    assert len(models.RegisterShift()) == 1

    models.RegisterShiftRound().populate()
    assert len(models.RegisterShiftRound()) == num_rounds
    for rnd in range(num_rounds):
        query = (models.RegisterShiftRound & proc & {'acquisition_round': rnd})
        assert_all_shapes(query, 'register_shift_round', rnd, 5, (50, 50, 50))

    models.RegisterDone().populate()
    viz_link = (models.RegisterDone & proc).fetch1('register_viz_link')
    assert viz_link.startswith(VIEWER_LINK)

    models.Normalize().populate()
    assert len(models.Normalize()) == 1

    models.NormalizeRound().populate()
    assert len(models.NormalizeRound()) == 2
    for rnd in [0, 1]:
        query = (models.NormalizeRound & proc & {'acquisition_round': rnd})
        path, path_viz = query.fetch1('normalize_round_path', 'normalize_round_viz_path')
        assert_shape(path, (1, 4, 50, 50, 50))
        assert_shape_cv(path_viz, rnd, (50, 50, 50, 4))

    models.NormalizeDone().populate()
    assert len(models.NormalizeDone()) == 1

    models.Featurize().populate()
    path = (models.Featurize & proc).fetch1('featurize_path')
    frame = storage.read_df(path).compute()
    assert frame.shape == (0, 21)

    models.NucleusSegment.populate()
    testqueue.check_and_purge(1)
    assert_all_shapes(models.NucleusSegment & proc, 'nucleus_segment', 0, 1, (50, 50, 50))

    models.CellSegment.populate()
    testqueue.check_and_purge(1)
    assert_all_shapes(models.CellSegment & proc, 'cell_segment', 2, 1, (50, 50, 50))

    models.CellExpand.populate()
    testqueue.check_and_purge(1)
    assert_all_shapes(models.CellExpand & proc, 'cell_expand', 2, 1, (50, 50, 50))

    models.ConvexHull.populate()
    hull_path = (models.ConvexHull & proc).fetch1('convex_hull_path')
    df_hulls = storage.read_df(hull_path).compute()
    assert df_hulls.shape == (0, 1)

    models.SegmentVizLink.populate()
    viz_link = (models.SegmentVizLink & proc).fetch1('segment_viz_link')
    assert viz_link.startswith(VIEWER_LINK)

    models.Analyze.populate()

    path = (models.Analyze & proc).fetch1('analyze_signal_path')
    frame = storage.read_df(path).compute()
    assert frame.shape == (0, 4)

    path = (models.Analyze & proc).fetch1('analyze_stats_path')
    frame = storage.read_df(path).compute()
    assert frame.shape == (0, 5)


def create_psf():
    psf = np.zeros((2, 3, 3, 3), np.uint16)
    psf[:, 1, 1, 1] = 1
    return xr.DataArray(psf, dims=['channel', 'z', 'y', 'x'], name='psf')


def create_dataset():
    shape = (50, 50, 50)
    pos = [(25, 25, 25)]

    def mkempty():
        return np.zeros(shape, dtype=np.uint16)

    def mkdata():
        return artificial.draw_spots(shape, pos, size=3, bitdepth=4).astype(np.uint16)

    data = da.stack([[mkdata(), mkdata(), mkempty(), mkempty(), mkempty()],
                     [mkdata(), mkdata(), mkempty(), mkempty(), mkempty()],
                     [mkdata(), mkdata(), mkdata(), mkdata(), mkempty()]])
    encoding = [['DAPI', 'combinatorial', 'combinatorial', 'combinatorial', 'combinatorial'],
                ['DAPI', 'combinatorial', 'combinatorial', 'combinatorial', 'combinatorial'],
                ['DAPI', None, 'TestGene', 'RNA', None]]

    dims = ['round', 'channel', 'z', 'y', 'x']
    coords = {d: range(s) for d, s in zip(dims, data.shape)}
    coords['encoding'] = (('round', 'channel'), encoding)
    attrs = {'resolution': [1, 1, 1], 'processing': [{'unittest': 'create_dataset'}]}

    return xr.DataArray(data, dims=dims, coords=coords, attrs=attrs, name='image')


def assert_shape(path, shape):
    data = storage.read_array(path)
    assert data.shape == shape


def assert_shape_cv(path, rnd, shape):
    data = storage.read_cloudvolume(path, rnd)
    assert data.shape == shape  # pylint: disable=no-member


def assert_all_shapes(query, prefix, rnd, nchan, shape_zyx):
    shape_zmax = (1, ) + shape_zyx[1:]

    path_names = [f'{prefix}_{suffix}' for suffix in ['path', 'z_path', 'viz_path', 'viz_z_path']]
    paths = query.fetch1(*path_names)

    assert_shape(paths[0], (1, nchan) + shape_zyx)
    assert_shape(paths[1], (1, nchan) + shape_zmax)
    assert_shape_cv(paths[2], rnd, shape_zyx[::-1] + (nchan, ))
    assert_shape_cv(paths[3], rnd, shape_zmax[::-1] + (nchan, ))


# @pytest.mark.slow  # 40 seconds
# @pytest.mark.bigdata
# @pytest.mark.gpu
# @pytest.mark.db
# def test_thick_pipeline_after_stitch(models, testqueue, tmp_path, monkeypatch):
#     monkeypatch.setenv('STARMAP_VIEWER', 'http://testviewer.science')
#     dataset_stitch = xr.open_zarr(str(TESTDATA_BIG / 'thick_e2e_test' / 'input'))
#     data_stitch = dataset_stitch['image']
#     data_stitch = data_stitch.sel(y=range(100), x=range(100))

#     acq_name = 'thick'
#     acq_path = tmp_path / 'raw' / acq_name
#     acq_path.mkdir(parents=True)

#     json_file = TESTDATA / 'thick_modelstest_config.json'
#     shutil.copy(json_file, acq_path)
#     done_file = str(acq_path / 'thickpline_test.done')

#     # Insert acquisition into database.
#     models.AcquisitionDoneFile.insert1(dict(acquisition_name=acq_name, acquisition_done_file=done_file))
#     models.Acquisition.populate()

#     # Set parameters for each pipeline stage
#     models.TiffStackParams().insert1(dict(tiff_stack_params_name='no-correction'))
#     models.PreprocessParams().insert1(dict(preprocess_params_name='passthrough'))
#     models.StitchParams.insert1(dict(stitch_params_name='adjacent', algorithm='adjacent', chunks=CHUNKS))

#     models.RegisterCalcStainParams.insert1(
#         dict(register_calc_stain_params_name='stain-r0-DAPI-up1',
#              register_calc_stain_round_base=0,
#              register_calc_stain_base='DAPI',
#              register_calc_stain_upsample_factor=1))
#     models.RegisterCalcCombParams.insert1(
#         dict(register_calc_comb_params_name='comb-c0-up1',
#              register_calc_comb_channel_base=0,
#              register_calc_comb_upsample_factor=1))
#     models.RegisterFullParams.insert1(dict(register_full_params_name='nosmooth', register_full_smoothing_factor=None))
#     models.RegisterShiftParams.insert1(
#         dict(register_shift_params_name='d4-o1', register_shift_depth=(0, 4, 4), register_shift_interpolation_order=1))

#     models.NucleusSegmentParams.insert1(
#         dict(nucleus_segment_params_name='cellpose-50',
#              nucleus_round_base=0,
#              nucleus_stain_base='DAPI',
#              model_type='cyto',
#              diameter=50,
#              depth=(0, 0, 0),
#              gpu=1,
#              net_avg=0,
#              augment=0,
#              tile=0,
#              cellprob_threshold=0))
#     # TODO: Get a test set with RNA stain.
#     models.CellSegmentParams.insert1(
#         dict(cell_segment_params_name='cellpose-50',
#              cell_round_base=9,
#              cell_stain_base='RNA',
#              model_type='cyto',
#              diameter=50,
#              depth=(0, 0, 0),
#              gpu=1,
#              net_avg=0,
#              augment=0,
#              tile=0,
#              cellprob_threshold=0))
#     models.CellExpandParams.insert1(dict(cell_expand_params_name='133-3', footprint=(1, 3, 3), iterations=3))
#     models.AnalyzeParams.insert1(dict(analyze_params_name='none', analyze_levels=[150, 200]))

#     # Insert a set of desired processing parameters for this acquisition.
#     params = dict(
#         specification_params_name='test-params',
#         tiff_stack_params_name='no-correction',
#         preprocess_params_name='passthrough',
#         stitch_params_name='adjacent',
#         register_calc_stain_params_name='stain-r0-DAPI-up1',
#         register_calc_comb_params_name='comb-c0-up1',
#         register_full_params_name='nosmooth',
#         register_shift_params_name='d4-o1',
#         nucleus_segment_params_name='cellpose-50',
#         cell_segment_params_name='cellpose-50',
#         cell_expand_params_name='133-3',
#         analyze_params_name='none',
#     )
#     models.Specification.insert1(params)
#     models.Processing.insert1({'acquisition_name': acq_name, 'specification_params_name': 'test-params'})

#     # Populate the expected per-round processings.  (This does not do any calculations.)
#     models.TiffStack().populate()
#     models.Preprocess().populate()
#     models.Stitch.populate()

#     tiff_stack = dict(acquisition_name=acq_name, tiff_stack_params_name='no-correction')
#     deconv = {**tiff_stack, 'preprocess_params_name': 'passthrough'}
#     stitch = {**deconv, 'stitch_params_name': 'adjacent'}

#     acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': acq_name}
#     for acq_round in acq_rounds.fetch('KEY'):
#         # Acquisition round inserted.
#         rnd = acq_round['acquisition_round']
#         prefix = str(acq_path / f'round_{rnd}')
#         models.AcquisitionRoundPrefix.insert1({**acq_round, 'acquisition_round_prefix': prefix})
#         md_key = {**acq_round, 'acquisition_round_stitch_params': [], 'acquisition_round_metadata': 0}
#         models.AcquisitionRoundMetadata.insert1(md_key, allow_direct_insert=True)

#         tiff_stack_round_key = {**tiff_stack, 'acquisition_round': rnd, 'tiff_stack_round_path': 'NOT_SET'}
#         models.TiffStackRound().insert1(tiff_stack_round_key, allow_direct_insert=True)

#         models.PreprocessRound().populate()

#         # Stitch is fake data from above.
#         stitch_path = str(tmp_path / 'stitch' / str(rnd))
#         stitch_round_key = {
#             **stitch, 'acquisition_round': rnd,
#             'stitch_round_path': stitch_path,
#             'stitch_round_solutions_path': ''
#         }
#         models.StitchRound.insert1(stitch_round_key, allow_direct_insert=True)
#         dask.compute(storage.write_array(data_stitch.sel(round=[rnd]), stitch_path))

#     models.StitchRoundViz().populate()
#     testqueue.check_and_purge(2)
#     models.StitchDone().populate()

#     models.RegisterCalcStain().populate()
#     models.RegisterCalcStainRound().populate()

#     for rnd in range(10):
#         query = (models.RegisterCalcStainRound & params & {'acquisition_round': rnd})
#         path = query.fetch1('register_calc_stain_round_path')
#         assert_shape(path, (5, 1, 1, 1, 5))

#     models.RegisterCalcComb().populate()
#     path = (models.RegisterCalcComb & params).fetch1('register_calc_comb_path')
#     assert path == ''

#     models.RegisterFull().populate()
#     models.RegisterFullRound().populate()

#     for rnd in range(10):
#         query = (models.RegisterFullRound & params & {'acquisition_round': rnd})
#         path = query.fetch1('register_full_round_path')
#         assert_shape(path, (5, 1, 1, 1, 5))

#     models.RegisterShift().populate()
#     models.RegisterShiftRound().populate()
#     testqueue.check_and_purge(2)

#     for rnd in range(10):
#         query = models.RegisterShiftRound & params & {'acquisition_round': rnd}
#         paths = [
#             'register_shift_round_path', 'register_shift_round_viz_path', 'register_shift_round_z_path',
#             'register_shift_round_viz_z_path'
#         ]
#         reg_path, viz_path, reg_z_path, viz_z_path = query.fetch1(*paths)

#         assert_shape(reg_path, (1, 5, 40, 100, 100))
#         assert_shape_cv(viz_path, rnd, (100, 100, 40, 5))

#         assert_shape(reg_z_path, (1, 5, 1, 100, 100))
#         assert_shape_cv(viz_z_path, rnd, (100, 100, 1, 5))

#     models.RegisterDone.populate()
#     reg_viz_link = (models.RegisterDone & params).fetch1('register_viz_link')
#     assert reg_viz_link.startswith(VIEWER_LINK)

#     models.NucleusSegment.populate()
#     testqueue.check_and_purge(1)

#     nuc_seg_path, nuc_seg_viz_path, nuc_seg_z_path, nuc_seg_viz_z_path = (models.NucleusSegment & params).fetch1(
#         'nucleus_segment_path', 'nucleus_segment_viz_path', 'nucleus_segment_z_path', 'nucleus_segment_viz_z_path')

#     assert_shape(nuc_seg_path, (1, 1, 40, 100, 100))
#     assert_shape(nuc_seg_z_path, (1, 1, 1, 100, 100))
#     assert_shape_cv(nuc_seg_viz_path, 0, (100, 100, 40, 1))
#     assert_shape_cv(nuc_seg_viz_z_path, 0, (100, 100, 1, 1))

#     models.CellSegment.populate()
#     testqueue.check_and_purge(1)

#     cell_seg_path, cell_seg_viz_path, cell_seg_z_path, cell_seg_viz_z_path = (models.CellSegment & params).fetch1(
#         'cell_segment_path', 'cell_segment_viz_path', 'cell_segment_z_path', 'cell_segment_viz_z_path')
#     assert_shape(cell_seg_path, (1, 1, 40, 100, 100))
#     assert_shape(cell_seg_z_path, (1, 1, 1, 100, 100))
#     assert_shape_cv(cell_seg_viz_path, 9, (100, 100, 40, 1))
#     assert_shape_cv(cell_seg_viz_z_path, 9, (100, 100, 1, 1))

#     models.CellExpand.populate()
#     testqueue.check_and_purge(1)

#     paths = ['cell_expand_path', 'cell_expand_viz_path', 'cell_expand_z_path', 'cell_expand_viz_z_path']
#     cell_ex_path, cell_ex_viz_path, cell_ex_z_path, cell_ex_viz_z_path = (models.CellExpand & params).fetch1(*paths)

#     assert_shape(cell_ex_path, (1, 1, 40, 100, 100))
#     assert_shape(cell_ex_z_path, (1, 1, 1, 100, 100))
#     assert_shape_cv(cell_ex_viz_path, 9, (100, 100, 40, 1))
#     assert_shape_cv(cell_ex_viz_z_path, 9, (100, 100, 1, 1))

#     models.ConvexHull.populate()

#     hull_path = (models.ConvexHull & params).fetch1('convex_hull_path')
#     df_hulls = storage.read_df(hull_path).compute()
#     assert df_hulls.shape == (9, 1)

#     models.SegmentVizLink.populate()

#     seg_viz_link = (models.SegmentVizLink & params).fetch1('segment_viz_link')
#     assert seg_viz_link.startswith(VIEWER_LINK)

#     models.Analyze.populate()

#     ana_signal_path = (models.Analyze & params).fetch1('analyze_signal_path')
#     df_signal = storage.read_df(ana_signal_path).compute()
#     assert df_signal.shape == (1200, 8)

#     ana_stats_path = (models.Analyze & params).fetch1('analyze_stats_path')
#     df_stats = storage.read_df(ana_stats_path).compute()
#     assert df_stats.shape == (24, 5)


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow
def test_thick_pipeline_stitch_nodeconv(models, testqueue):
    acq_name = 'testacq'
    prefix = 'testacq_round0_2020-02-03_14.16.23'
    done_file = TESTDATA_BIG / 'models_test' / acq_name / (prefix + '.done')

    # Insert a set of desired processing parameters
    models.TiffStackParams().insert1(dict(tiff_stack_params_name='no-correction'))
    models.PreprocessParams().insert1(dict(preprocess_params_name='passthrough'))
    models.StitchParams().insert1(
        dict(stitch_params_name='tstitch', algorithm='terastitch', stitch_channel=0, chunks=CHUNKS, use_gpu=True))

    params = {
        'specification_params_name': 'test-params',
        'tiff_stack_params_name': 'no-correction',
        'preprocess_params_name': 'passthrough',
        'stitch_params_name': 'tstitch',
    }
    models.Specification.insert1(params)

    # Insert the acquisition done file.

    models.AcquisitionDoneFile().insert1(dict(acquisition_name=acq_name, acquisition_done_file=str(done_file)))
    models.Acquisition().populate()
    models.AcquisitionRoundPrefix().insert1(
        dict(acquisition_name=acq_name, acquisition_round=0, acquisition_round_prefix=prefix))
    models.AcquisitionRoundMetadata().populate()

    models.Processing.insert1({'acquisition_name': acq_name, 'specification_params_name': 'test-params'})

    models.TiffStack().populate()
    models.TiffStackRound().populate()

    models.Preprocess().populate()
    models.PreprocessRound().populate()

    models.Stitch().populate()
    models.StitchRound().populate()

    stitch_solutions_path = (models.StitchRound & params).fetch1('stitch_round_solutions_path')
    xml_files = io.listdir(stitch_solutions_path)
    expected_xml_files = {
        'CH_0_displproj.xml', 'CH_0_import.xml', 'CH_0_placetiles.xml', 'CH_0_displthres.xml', 'CH_0_displcompute.xml',
        'CH_0.xml', 'CH_1.xml', 'CH_1_import.xml', 'xml_import.xml'
    }
    assert set(xml_files) == expected_xml_files

    stitch_path = (models.StitchRound & params).fetch1('stitch_round_path')
    stitch_arr = storage.read_array(stitch_path)
    assert stitch_arr.shape == (1, 2, 55, 3973, 3964)

    models.StitchRoundViz().populate()
    testqueue.check_and_purge(2)

    models.StitchDone().populate()
    models.StitchVizLink().populate()

    stitch_viz_link = (models.StitchVizLink & params).fetch1('stitch_viz_link')
    assert stitch_viz_link.startswith(VIEWER_LINK)


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow
@pytest.mark.gpu
def test_thick_pipeline_deconvolve(models):
    acq_name = 'testacq'
    prefix = 'testacq_round0_2020-02-03_14.16.23'
    done_file = str(TESTDATA_BIG / 'models_test' / acq_name / (prefix + '.done'))

    psf_dir = str(TESTDATA / 'psf_2channel')

    # Insert a set of desired processing parameters
    models.TiffStackParams().insert1(dict(tiff_stack_params_name='no-correction'))
    models.PreprocessParams().insert1(
        dict(preprocess_params_name='testpsf',
             preprocess_psf_dirname=psf_dir,
             preprocess_depth_psf_multiplier=1,
             preprocess_deconv_iters=1,
             preprocess_bg_subtract=110))

    params = {
        'specification_params_name': 'test-params',
        'tiff_stack_params_name': 'no-correction',
        'preprocess_params_name': 'testpsf',
    }
    models.Specification.insert1(params)

    # Insert the acquisition done file.

    models.AcquisitionDoneFile().insert1(dict(acquisition_name=acq_name, acquisition_done_file=done_file))
    models.Acquisition().populate()
    models.AcquisitionRoundPrefix().insert1(
        dict(acquisition_name=acq_name, acquisition_round=0, acquisition_round_prefix=prefix))
    models.AcquisitionRoundMetadata().populate()

    models.Processing.insert1({'acquisition_name': acq_name, 'specification_params_name': 'test-params'})

    models.TiffStack().populate()
    models.TiffStackRound().populate()

    models.Preprocess().populate()
    with dask.config.set(scheduler='synchronous'):
        models.PreprocessRound().populate()

    tiff_path = models.TiffStackRound().fetch1('tiff_stack_round_path')
    deconv_path = models.PreprocessRound().fetch1('preprocess_round_path')

    # Round 0 (DAPI) should not be changed.
    tiff_0 = io_lib.read_tiff(tiff_path + '/CH_0/F00.tif')
    deconv_0 = io_lib.read_tiff(deconv_path + '/CH_0/F00.tif')
    np.testing.assert_equal(tiff_0, deconv_0)

    # Round 1 should have been deconvolved, and so be different.
    tiff_1 = io_lib.read_tiff(tiff_path + '/CH_1/F00.tif')
    deconv_1 = io_lib.read_tiff(deconv_path + '/CH_1/F00.tif')
    assert not np.array_equal(tiff_1, deconv_1)
