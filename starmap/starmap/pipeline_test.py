"""Tests for pipeline_test.py"""
from datetime import datetime
import pathlib
import shutil
import uuid

import dask
import numpy as np
import pytest
import tifffile

from starmap import io
from starmap import io_lib
from starmap import raw_data
from starmap import storage

TESTDATA = pathlib.Path(__file__).parent / 'testdata'
CHUNKS = (128, 512, 512)

DETECTED_GENES = {
    'Bcl11b', 'Calb2', 'Caln1', 'Camk2d', 'Cdh13', 'Chodl', 'Clstn2', 'Col25a1', 'Cort', 'Cryab', 'Ctgf', 'Dcn',
    'Ddah1', 'Gad1', 'Garnl3', 'Gnal', 'Gnb4', 'Gpc6', 'Gpr139', 'Id2', 'Igfbp5', 'Inadl', 'Lgals1', 'Lmo1', 'Lpl',
    'Necab1', 'Nell1', 'Nfia', 'Nfib', 'Nnat', 'Nr2f2', 'Ntng1', 'Nxph1', 'Nxph4', 'Olig1', 'Pcdh11x', 'Pcdh17',
    'Pcdh7', 'Pcp4', 'Pcp4l1', 'Pdgfra', 'Pdyn', 'Penk', 'Pitpnc1', 'Ptn', 'Ptprd', 'Ptpru', 'Rhou', 'Serpini1',
    'Shisa6', 'Siglech', 'Slc17a7', 'Sncg', 'Sox5', 'Spon1', 'Sv2c', 'Tac2', 'Timp2', 'Tox', 'Vwc2', 'Wnt5a'
}


@pytest.fixture(name='models')
def fixture_models(tmp_path, monkeypatch):
    monkeypatch.setenv('STARMAP_PROCESSED_DATA_PATH', str(tmp_path / 'processed'))
    monkeypatch.setenv('STARMAP_VIZ_DATA_PATH', str(tmp_path / 'viz'))
    monkeypatch.setenv('STARMAP_DB_PREFIX', 'dev_test' + uuid.uuid4().hex[:16])
    from starmap import pipeline
    schema, models = pipeline.get_schema_and_models()
    yield models
    schema.drop(force=True)


def setup_fake_acq(models, tmp_path):
    """Insert metadata for a fake acquisition."""
    json_file = TESTDATA / '20201028ofc200retro4v2_ofc200_bc5_t4sm_v2_config.json'

    acq_name = '20201028ofc200retro4v2'
    acq_path = tmp_path / acq_name
    acq_path.mkdir()

    shutil.copy(json_file, acq_path)

    done_file = str(acq_path / 'thinpline_test.done')
    models.AcquisitionDoneFile.insert1(dict(acquisition_name=acq_name, acquisition_done_file=done_file))
    models.Acquisition.populate()

    return {'acquisition_name': acq_name}


def setup_fake_data(spec_acq, tiff_stack_params_name, models, tmp_path, testdata_big):
    # Keys for the fake data
    tiff_stack = {**spec_acq, 'tiff_stack_params_name': tiff_stack_params_name}

    data = storage.read_array(str(testdata_big / '20201028ofc200retro4v2.stamp'))

    models.TiffStack().populate()

    acq_rounds = models.Acquisition.AcquisitionRound() & spec_acq
    for acq_round in acq_rounds.fetch('KEY'):
        rnd = acq_round['acquisition_round']

        prefix = str(tmp_path / 'acq_rounds' / f'round_{rnd}')
        models.AcquisitionRoundPrefix.insert1({**acq_round, 'acquisition_round_prefix': prefix})

        metadata = raw_data.ImsMetadata(resolution=data.attrs['resolution'],
                                        shape=data.shape[2:],
                                        num_channels=data.shape[1],
                                        dtype=data.dtype.str,
                                        fov_len=1)
        md_key = {**acq_round, 'acquisition_round_stitch_params': [], 'acquisition_round_metadata': metadata}
        models.AcquisitionRoundMetadata.insert1(md_key, allow_direct_insert=True)

        tiff_path = tmp_path / 'tiff_stack' / f'rnd{rnd}'
        tiff_stack_round_key = {
            **tiff_stack, 'acquisition_round': rnd,
            'tiff_stack_round_path': str(tiff_path),
            'tiff_stack_round_begin_ts': datetime.now()
        }
        models.TiffStackRound().insert1(tiff_stack_round_key, allow_direct_insert=True)

        # Write fake data to tiff stack.
        data_rnd = data.sel(round=rnd)
        for chn in data_rnd['channel']:
            data_chn = data_rnd.sel(channel=chn)
            tiff_path_chn = tiff_path / f'CH_{chn.item()}' / 'F0.tif'
            tiff_path_chn.parent.mkdir(parents=True)
            tifffile.imwrite(tiff_path_chn, data_chn.data)

    return data.shape[2:]


def setup_test_pipeline_spec(models):
    psf_dirname = str(TESTDATA / 'psf' / 'config4.ijm')

    models.TiffStackParams().insert1(dict(tiff_stack_params_name='no-correction'))
    models.PreprocessParams.insert1(
        dict(preprocess_params_name='deconv',
             preprocess_psf_dirname=psf_dirname,
             preprocess_depth_psf_multiplier=1,
             preprocess_deconv_iters=15,
             preprocess_bg_subtract=100))
    models.StitchParams.insert1(
        dict(stitch_params_name='test-fov1', algorithm='adjacent', layout=[[[0]]], chunks=CHUNKS))
    models.RegisterCalcStainParams.insert1(
        dict(register_calc_stain_params_name='stain-r0-DAPI-up1',
             register_calc_stain_round_base=0,
             register_calc_stain_base='DAPI',
             register_calc_stain_upsample_factor=2))
    models.RegisterCalcCombParams.insert1(
        dict(register_calc_comb_params_name='comb-c0-up1',
             register_calc_comb_channel_base=1,
             register_calc_comb_upsample_factor=2))
    models.RegisterFullParams.insert1(dict(register_full_params_name='nosmooth', register_full_smoothing_factor=None))
    models.RegisterShiftParams.insert1(
        dict(register_shift_params_name='d4-o1', register_shift_depth=(0, 30, 30),
             register_shift_interpolation_order=3))
    models.NormalizeParams.insert1(dict(normalize_params_name='chan1', normalize_channel_base=1))
    models.FeaturizeParams.insert1(
        dict(featurize_params_name='r0-3/5/5',
             featurize_depth=(0, 10, 10),
             featurize_minmass=100,
             featurize_diameter=(3, 5, 5),
             featurize_separation=(3, 5, 5),
             featurize_crop=[3, 5, 5],
             featurize_confidence_threshold=5))
    models.NucleusSegmentParams.insert1(
        dict(nucleus_segment_params_name='cellpose-100',
             nucleus_round_base=0,
             nucleus_stain_base='DAPI',
             model_type='cyto',
             diameter=100,
             depth=(0, 0, 0),
             gpu=1,
             net_avg=0,
             augment=0,
             tile=0,
             cellprob_threshold=0))
    models.CellSegmentParams.insert1(
        dict(cell_segment_params_name='cellpose-100',
             cell_round_base=7,
             cell_stain_base='RNA',
             model_type='cyto',
             diameter=100,
             depth=(0, 0, 0),
             gpu=1,
             net_avg=0,
             augment=0,
             tile=0,
             cellprob_threshold=0))
    models.CellExpandParams.insert1(dict(cell_expand_params_name='133-3', footprint=(1, 3, 3), iterations=3))
    models.AnalyzeParams.insert1(dict(analyze_params_name='none'))
    return dict(tiff_stack_params_name='no-correction',
                preprocess_params_name='deconv',
                stitch_params_name='test-fov1',
                register_calc_stain_params_name='stain-r0-DAPI-up1',
                register_calc_comb_params_name='comb-c0-up1',
                register_full_params_name='nosmooth',
                register_shift_params_name='d4-o1',
                normalize_params_name='chan1',
                featurize_params_name='r0-3/5/5',
                nucleus_segment_params_name='cellpose-100',
                cell_segment_params_name='cellpose-100',
                cell_expand_params_name='133-3',
                analyze_params_name='none')


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow(reason='3 minutes 46 seconds')
def test_full_after_stack(models, tmp_path, testdata_big, testqueue, random, mxrandom, darandom):
    # Setup the parameters for the pipeline
    spec_acq = setup_fake_acq(models, tmp_path)
    spec_pipeline = setup_test_pipeline_spec(models)

    # Insert full pipeline specification and use it to setup processing metadata.
    spec_name = {'specification_params_name': 'test-params'}
    spec = {**spec_name, **spec_pipeline}
    models.Specification.insert1(spec)
    proc = {**spec_acq, **spec_name}
    models.Processing.insert1(proc)

    # Insert fake metadata and data for everything up to stitch.
    shape_zyx = setup_fake_data(spec_acq, spec['tiff_stack_params_name'], models, tmp_path, testdata_big)

    num_rounds = len(models.Acquisition.AcquisitionRound())
    num_comb_rounds = len(models.Acquisition.AcquisitionRound() & {'acquisition_round_kind': 'combinatorial'})
    num_comb_channels = 4

    models.Preprocess().populate()
    assert len(models.Preprocess()) == 1

    # Do deconvolution of each tiff image sequentially, so the GPU does not get overwhelmed.
    with dask.config.set(scheduler='synchronous'):
        models.PreprocessRound().populate()
    assert len(models.PreprocessRound()) == num_rounds

    models.Stitch().populate()
    assert len(models.Stitch()) == 1

    models.StitchRound().populate()
    assert len(models.StitchRound()) == num_rounds

    models.StitchRoundConvert().populate()
    assert len(models.StitchRoundConvert()) == num_rounds
    for rnd in range(num_rounds):
        query = (models.StitchRoundConvert & proc & {'acquisition_round': rnd})
        assert_all_shapes(query, 'stitch_round_convert', rnd, 5, shape_zyx, skip_orig=True)
        assert_all_stats(query, 'stitch_round_convert', rnd, 5)

    models.StitchRoundViz().populate()
    assert len(models.StitchRoundViz()) == num_rounds

    models.StitchDone().populate()
    assert len(models.StitchDone()) == 1

    models.StitchViz().populate()
    assert len(models.StitchViz()) == 1

    # Run the registration
    models.RegisterCalcStain().populate()
    assert len(models.RegisterCalcStain()) == 1

    models.RegisterCalcStainRound().populate()
    assert len(models.RegisterCalcStainRound()) == num_rounds
    for rnd in range(num_rounds):
        query = (models.RegisterCalcStainRound & proc & {'acquisition_round': rnd})
        path = query.fetch1('register_calc_stain_round_path')
        assert_shape(path, (1, 5, 1, 1, 1, 5))

    models.RegisterCalcComb().populate()
    assert len(models.RegisterCalcComb()) == 1
    path = (models.RegisterCalcComb & proc).fetch1('register_calc_comb_path')
    assert_shape(path, (num_comb_rounds, num_comb_channels, 1, 1, 1, 3, 5))

    models.RegisterFull().populate()
    assert len(models.RegisterFull()) == 1

    # Not strictly necessary to do this synchronously, but it seems to alleviate a problem
    # that sometimes occurs where the viz stats histogram values do not get written for one
    # round.  (No idea why -- the round left out is random, and the bins do get written.)
    with dask.config.set(scheduler='synchronous'):
        models.RegisterFullRound().populate()

    assert len(models.RegisterFullRound()) == num_rounds
    for rnd in range(num_rounds):
        query = (models.RegisterFullRound & proc & {'acquisition_round': rnd})
        path = query.fetch1('register_full_round_path')
        assert_shape(path, (1, 5, 1, 1, 1, 3))

    models.RegisterShift().populate()
    assert len(models.RegisterShift()) == 1

    models.RegisterShiftRound().populate()
    assert len(models.RegisterShiftRound()) == num_rounds
    for rnd in range(num_rounds):
        query = (models.RegisterShiftRound & proc & {'acquisition_round': rnd})
        assert_all_shapes(query, 'register_shift_round', rnd, 5, shape_zyx)
        assert_all_stats(query, 'register_shift_round', rnd, 5)

    models.RegisterShiftRoundViz().populate()
    assert len(models.RegisterShiftRoundViz()) == num_rounds

    models.RegisterDone().populate()
    assert len(models.RegisterDone & proc) == 1

    models.RegisterViz().populate()
    assert len(models.RegisterViz & proc) == 1

    models.Normalize().populate()
    assert len(models.Normalize()) == 1

    models.NormalizeRound().populate()
    assert len(models.NormalizeRound()) == num_comb_rounds
    for rnd in range(num_comb_rounds):
        query = (models.NormalizeRound & proc & {'acquisition_round': rnd})
        assert_all_shapes(query, 'normalize_round', rnd, num_comb_channels, shape_zyx)
        assert_all_stats(query, 'normalize_round', rnd, num_comb_channels)

    models.NormalizeDone().populate()
    assert len(models.NormalizeDone()) == 1

    models.Featurize().populate()
    path = (models.Featurize & proc).fetch1('featurize_coords_path')
    frame = storage.read_df(path).compute()
    # assert frame.shape == (612, 9)

    path = (models.Featurize & proc).fetch1('featurize_signal_path')
    frame = storage.read_df(path).compute()
    # assert frame.shape == (14688, 3)

    models.GeneViz().populate()
    # assert len(models.GeneViz() & proc) == 1

    gene_calls = (models.GeneViz.GeneAnnotation & proc).fetch('gene_annotation_call')
    # assert set(gene_calls) == DETECTED_GENES

    models.NucleusSegment.populate()
    testqueue.check_and_purge(1)
    assert_all_shapes(models.NucleusSegment & proc, 'nucleus_segment', 0, 1, shape_zyx)

    models.CellSegment.populate()
    testqueue.check_and_purge(1)
    assert_all_shapes(models.CellSegment & proc, 'cell_segment', 7, 1, shape_zyx)

    models.CellExpand.populate()
    testqueue.check_and_purge(1)
    assert_all_shapes(models.CellExpand & proc, 'cell_expand', 7, 1, shape_zyx)

    models.SegmentViz.populate()
    assert len(models.SegmentViz & proc) == 1

    models.ConvexHull.populate()
    hull_path = (models.ConvexHull & proc).fetch1('convex_hull_path')
    df_hulls = storage.read_df(hull_path).compute()
    assert df_hulls.shape == (88, 1)

    models.FeatureHullJoin.populate()
    path = (models.FeatureHullJoin & proc).fetch1('feature_hull_join_path')
    frame = storage.read_df(path).compute()
    #assert frame.shape == (141, 1)

    models.Analyze.populate()

    path = (models.Analyze & proc).fetch1('analyze_signal_path')
    frame = storage.read_df(path).compute()
    assert frame.shape == (812, 4)

    path = (models.Analyze & proc).fetch1('analyze_stats_path')
    frame = storage.read_df(path).compute()
    assert frame.shape == (203, 5)


def assert_shape(path, shape):
    data = storage.read_array(path)
    assert data.shape == shape, path


def assert_shape_cv(path, rnd, shape):
    data = storage.read_cloud_volume(path, rnd)
    assert data.shape == shape, path  # pylint: disable=no-member


def assert_shape_tiff(path, shape):
    data = io_lib.read_tiff(path)
    assert data.shape == shape, path


def assert_all_shapes(query, prefix, rnd, nchan, shape_zyx, skip_orig=False):
    shape_zmax = (1, ) + shape_zyx[1:]

    suffixes = ['z_path', 'viz_path', 'viz_z_path', 'tiff_path']
    if not skip_orig:
        suffixes.append('path')
    path_names = [f'{prefix}_{suffix}' for suffix in suffixes]
    paths = query.fetch1(*path_names)

    assert_shape(paths[0], (1, nchan) + shape_zmax)  # z_path
    assert_shape_cv(paths[1], rnd, shape_zyx[::-1] + (nchan, ))  # viz_path
    assert_shape_cv(paths[2], rnd, shape_zmax[::-1] + (nchan, ))  # viz_z_path
    assert_shape_tiff(paths[3], (1, nchan) + shape_zmax)  # tiff_path
    if not skip_orig:
        assert_shape(paths[4], (1, nchan) + shape_zyx)  # path


def assert_all_stats(query, prefix, rnd, nchan):
    path_names = [f'{prefix}_{suffix}' for suffix in ['viz_path', 'viz_z_path']]
    paths = query.fetch1(*path_names)
    for path in paths:
        assert_stats_path(path, rnd, nchan)


def assert_stats_path(path, rnd, nchan):
    import dask.array as da
    path_stats = io.join(path, str(rnd), 'stats')
    bins = da.from_zarr(io.join(path_stats, 'bins.zarr')).compute(scheduler='synchronous')
    assert bins.ndim == 1, path_stats
    hist = da.from_zarr(io.join(path_stats, 'hist.zarr')).compute(scheduler='synchronous')
    assert hist.ndim == 2, path_stats
    assert hist.shape[0] == nchan, path_stats
    assert len(bins) == hist.shape[1] + 1, path_stats


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow
def test_pipeline_stitch_nodeconv(models, testdata_big, testqueue):
    acq_name = 'testacq'
    prefix = 'testacq_round0_2020-02-03_14.16.23'
    done_file = testdata_big / 'models_test' / acq_name / (prefix + '.done')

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

    models.StitchRoundConvert().populate()
    testqueue.check_and_purge(2)
    models.StitchRoundViz().populate()

    models.StitchDone().populate()
    models.StitchViz().populate()

    assert len(models.StitchViz & params) == 1


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow
@pytest.mark.gpu
def test_pipeline_deconvolve(models, testdata_big):
    acq_name = 'testacq'
    prefix = 'testacq_round0_2020-02-03_14.16.23'
    done_file = str(testdata_big / 'models_test' / acq_name / (prefix + '.done'))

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
