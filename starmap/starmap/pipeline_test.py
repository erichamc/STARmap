"""Tests for pipeline_test.py"""
import pathlib
import shutil
import uuid
from datetime import datetime

import numpy as np
import pytest
import tifffile
import xarray as xr

from starmap import data, pipeline_local, storage
from starmap.pipeline_test_utils import assert_viz_shapes, assert_viz_stats

TESTDATA = pathlib.Path(__file__).parent / "testdata"


@pytest.fixture(name="models")
def fixture_models(tmp_path, monkeypatch):
    monkeypatch.setenv("STARMAP_PROCESSED_DATA_PATH", str(tmp_path / "processed"))
    monkeypatch.setenv("STARMAP_VIZ_DATA_PATH", str(tmp_path / "viz"))
    monkeypatch.setenv("STARMAP_DB_PREFIX", "dev_test" + uuid.uuid4().hex[:16])
    from starmap import pipeline

    schema, models = pipeline.get_schema_and_models()
    yield models
    schema.drop(force=True)


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow(reason="XX minutes")
@pytest.mark.filterwarnings(
    "ignore:chunk size balancing not possible with given chunks:UserWarning:dask.array.rechunk"
)
def test_single_round_combinatorial(models, tmp_path, testdata_big, testqueue):

    models.TiffStackParams().insert1(dict(tiff_stack_params_name="tiff"))

    psf_dirname = str(TESTDATA / "psf" / "config4.ijm")
    models.PreprocessParams.insert1(
        dict(
            preprocess_params_name="preprocess",
            preprocess_psf_dirname=psf_dirname,
            preprocess_depth_psf_multiplier=1,
            preprocess_deconv_iters=15,
            preprocess_bg_subtract=100,
        )
    )

    models.StitchParams.insert1(
        dict(
            stitch_params_name="stitch",
            algorithm="adjacent",
            layout=[[[0]]],
            chunks=(128, 512, 512),
        )
    )
    models.RegisterCombParams.insert1(
        dict(
            register_comb_params_name="reg-comb",
            register_comb_channel_base=1,
            register_comb_upsample_factor=1,
        )
    )
    models.RegisterStainParams.insert1(
        dict(
            register_stain_params_name="reg-stain",
            register_stain_round_base=0,
            register_stain_base="DAPI",
            register_stain_upsample_factor=1,
        )
    )
    models.RegisterFullParams.insert1(
        dict(register_full_params_name="reg-full", register_full_smoothing_factor=None)
    )
    models.RegisterShiftParams.insert1(
        dict(
            register_shift_params_name="reg-shift",
            register_shift_depth=(0, 30, 30),
            register_shift_interpolation_order=3,
        )
    )

    models.NormalizeParams.insert1(
        dict(normalize_params_name="norm", normalize_channel_base=1)
    )
    models.FeaturizeParams.insert1(
        dict(
            featurize_params_name="featurize",
            featurize_minmass=100,
            featurize_diameter_nm=500,
            featurize_separation_nm=500,
            featurize_crop_nm=500,
            featurize_confidence_threshold=5,
        )
    )

    spec_pipeline = dict(
        tiff_stack_params_name="tiff",
        preprocess_params_name="preprocess",
        stitch_params_name="stitch",
        register_stain_params_name="reg-stain",
        register_comb_params_name="reg-comb",
        register_full_params_name="reg-full",
        register_shift_params_name="reg-shift",
        normalize_params_name="norm",
        featurize_params_name="featurize",
    )

    acq_name = "single_round_combinatorial"

    api = data.DataApi(acq_name, "test-params")

    (
        proc,
        shape_zyx,
        num_rounds,
        num_channels,
        num_comb_rounds,
        num_comb_channels,
    ) = setup_pipeline(
        models,
        tmp_path,
        testdata_big,
        spec_pipeline,
        acq_name=acq_name,
        json_file=TESTDATA / "single_round_combinatorial_test_config.json",
        subdir="single_round_combinatorial.stamp",
    )

    check_to_registration(models, proc, num_rounds, num_channels, shape_zyx)

    # Special check that single round has all-zero shifts.
    shifts = (models.RegisterFullRound & proc & {"acquisition_round": 0}).fetch1(
        "register_full_round"
    )
    shifts = xr.DataArray.from_dict(shifts)
    assert np.count_nonzero(shifts) == 0

    check_combinatorial(
        models,
        proc,
        api,
        num_comb_rounds,
        num_comb_channels,
        shape_zyx,
        num_features=519,
        detected_genes=set({}),
        num_feature_segments_join=None,
    )


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow(reason="1 minute")
@pytest.mark.filterwarnings(
    "ignore:No maxima survived mass- and size-based filtering:UserWarning:trackpy.feature"
)
def test_bOt16smv2(
    models, tmp_path, testdata_big, testqueue, random, mxrandom, darandom
):

    setup_common_spec(models, dna_rnd=2)

    models.PreprocessParams.insert1(
        dict(preprocess_params_name="preprocess", preprocess_bg_subtract=100)
    )
    models.RegisterCombParams.insert1(dict(register_comb_params_name="reg-comb"))
    models.FeaturizeSparseParams.insert1(
        dict(
            featurize_sparse_params_name="featurize-sparse",
            featurize_sparse_minmass=50,
            featurize_sparse_diameter_nm=500,
            featurize_sparse_separation_nm=2500,
            featurize_sparse_crop_nm=500,
        )
    )
    models.AnalyzeCarryOverParams.insert1(
        dict(
            analyze_carry_over_params_name="analyze-carry-over",
            analyze_carry_over_round_start=0,
            analyze_carry_over_round_stop=2,
            analyze_carry_over_channels=(1, 2, 3, 4),  # 0 is DAPI
            analyze_carry_over_min_quantile=0.6,
            analyze_carry_over_max_quantile=0.99,
        )
    )
    models.CorrectCarryOverParams.insert1(
        dict(correct_carry_over_params_name="corr_carry")
    )

    spec_pipeline = dict(
        tiff_stack_params_name="tiff",
        preprocess_params_name="preprocess",
        stitch_params_name="stitch",
        register_stain_params_name="reg-stain",
        register_comb_params_name="reg-comb",
        register_full_params_name="reg-full",
        register_shift_params_name="reg-shift",
        featurize_sparse_params_name="featurize-sparse",
        analyze_carry_over_params_name="analyze-carry-over",
        nucleus_segment_params_name="nuc-seg",
        cell_segment_params_name="cell-seg",
        cell_expand_params_name="cell-exp",
        analyze_params_name="ana",
        correct_carry_over_params_name="corr_carry",
    )

    acq_name = "bOt16smv2"

    api = data.DataApi(acq_name, "test-params")

    (
        proc,
        shape_zyx,
        num_rounds,
        num_channels,
        num_comb_rounds,
        num_comb_channels,
    ) = setup_pipeline(
        models,
        tmp_path,
        testdata_big,
        spec_pipeline,
        acq_name=acq_name,
        json_file=TESTDATA / "bOt16smv2_OFC40_odt_config.json",
        subdir="bOt16smv2.stamp",
    )

    assert num_comb_rounds == 0
    assert num_comb_channels == 0

    check_to_registration(models, proc, num_rounds, num_channels, shape_zyx)
    check_segmentation(models, proc, api, shape_zyx, num_hulls=36)
    check_sequential(api, num_analyze_stats=56, num_analyze_signals=736)
    check_carry_over(
        models,
        proc,
        api,
        num_rounds,
        num_channels,
        num_features_sparse=64,
        num_feature_sparse_segments_join=50,
        num_carry_over=1,
        num_carry_over_per_channel=1,
        num_carry_over_dots=12,
        num_corrected_labels=36,
    )
    check_combinatorial(
        models,
        proc,
        api,
        0,
        0,
        shape_zyx,
        num_features=None,
        detected_genes=None,
        num_feature_segments_join=None,
    )


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow(reason="4 minutes")
@pytest.mark.filterwarnings(
    "ignore:chunk size balancing not possible with given chunks:UserWarning:dask.array.rechunk"
)
def test_20201028ofc200retro4v2(
    models, tmp_path, testdata_big, testqueue, random, mxrandom, darandom
):
    detected_genes = {
        "Bcl11b",
        "Calb2",
        "Caln1",
        "Camk2d",
        "Chodl",
        "Clstn2",
        "Col25a1",
        "Cort",
        "Cox6a2",
        "Cryab",
        "Dcn",
        "Ddah1",
        "Dpy19l1",
        "Gad1",
        "Garnl3",
        "Gnal",
        "Gnb4",
        "Gpc6",
        "Gpr139",
        "Id2",
        "Igfbp5",
        "Inadl",
        "Lgals1",
        "Lpl",
        "Necab1",
        "Nfia",
        "Nfib",
        "Nnat",
        "Nr2f2",
        "Ntng1",
        "Nxph1",
        "Nxph4",
        "Olig1",
        "Pcdh11x",
        "Pcdh17",
        "Pcp4",
        "Pcp4l1",
        "Pdgfra",
        "Pdyn",
        "Penk",
        "Pitpnc1",
        "Ptn",
        "Ptprd",
        "Ptpru",
        "Rhou",
        "Serpini1",
        "Shisa6",
        "Slc17a7",
        "Sncg",
        "Sox5",
        "Spon1",
        "Stxbp6",
        "Sv2c",
        "Tac2",
        "Timp2",
        "Tox",
        "Vwc2",
    }

    setup_common_spec(models, dna_rnd=7)

    psf_dirname = str(TESTDATA / "psf" / "config4.ijm")
    models.PreprocessParams.insert1(
        dict(
            preprocess_params_name="preprocess",
            preprocess_psf_dirname=psf_dirname,
            preprocess_depth_psf_multiplier=1,
            preprocess_deconv_iters=15,
            preprocess_bg_subtract=100,
        )
    )
    models.RegisterCombParams.insert1(
        dict(
            register_comb_params_name="reg-comb",
            register_comb_channel_base=1,
            register_comb_upsample_factor=2,
        )
    )
    models.NormalizeParams.insert1(
        dict(normalize_params_name="norm", normalize_channel_base=1)
    )
    models.FeaturizeParams.insert1(
        dict(
            featurize_params_name="featurize",
            featurize_minmass=100,
            featurize_diameter_nm=500,
            featurize_separation_nm=500,
            featurize_crop_nm=500,
            featurize_confidence_threshold=5,
        )
    )

    spec_pipeline = dict(
        tiff_stack_params_name="tiff",
        preprocess_params_name="preprocess",
        stitch_params_name="stitch",
        register_stain_params_name="reg-stain",
        register_comb_params_name="reg-comb",
        register_full_params_name="reg-full",
        register_shift_params_name="reg-shift",
        normalize_params_name="norm",
        featurize_params_name="featurize",
        nucleus_segment_params_name="nuc-seg",
        cell_segment_params_name="cell-seg",
        cell_expand_params_name="cell-exp",
        analyze_params_name="ana",
    )

    acq_name = "20201028ofc200retro4v2"

    api = data.DataApi(acq_name, "test-params")

    (
        proc,
        shape_zyx,
        num_rounds,
        num_channels,
        num_comb_rounds,
        num_comb_channels,
    ) = setup_pipeline(
        models,
        tmp_path,
        testdata_big,
        spec_pipeline,
        acq_name=acq_name,
        json_file=TESTDATA / "20201028ofc200retro4v2_ofc200_bc5_t4sm_v2_config.json",
        subdir="20201028ofc200retro4v2.stamp",
    )

    check_to_registration(models, proc, num_rounds, num_channels, shape_zyx)
    check_segmentation(models, proc, api, shape_zyx, num_hulls=224)
    check_sequential(api, num_analyze_stats=287, num_analyze_signals=2048)
    check_combinatorial(
        models,
        proc,
        api,
        num_comb_rounds,
        num_comb_channels,
        shape_zyx,
        num_features=515,
        detected_genes=detected_genes,
        num_feature_segments_join=345,
    )


def setup_common_spec(models, dna_rnd):
    models.TiffStackParams().insert1(dict(tiff_stack_params_name="tiff"))
    models.StitchParams.insert1(
        dict(
            stitch_params_name="stitch",
            algorithm="adjacent",
            layout=[[[0]]],
            chunks=(128, 512, 512),
        )
    )
    models.RegisterStainParams.insert1(
        dict(
            register_stain_params_name="reg-stain",
            register_stain_round_base=0,
            register_stain_base="DAPI",
            register_stain_upsample_factor=2,
        )
    )
    models.RegisterFullParams.insert1(
        dict(register_full_params_name="reg-full", register_full_smoothing_factor=None)
    )
    models.RegisterShiftParams.insert1(
        dict(
            register_shift_params_name="reg-shift",
            register_shift_depth=(0, 30, 30),
            register_shift_interpolation_order=3,
        )
    )
    models.NucleusSegmentParams.insert1(
        dict(
            nucleus_segment_params_name="nuc-seg",
            nucleus_round_base=0,
            nucleus_stain_base="DAPI",
            model_type="cyto",
            diameter_um=10,
            gpu=1,
            net_avg=0,
            augment=0,
            tile=0,
            cellprob_threshold=0,
        )
    )
    models.CellSegmentParams.insert1(
        dict(
            cell_segment_params_name="cell-seg",
            cell_round_base=dna_rnd,
            cell_stain_base="RNA",
            nucleus_round_base=0,
            nucleus_stain_base="DAPI",
            diameter_um=10,
            gpu=1,
            net_avg=0,
            augment=0,
            tile=0,
            cellprob_threshold=0,
        )
    )
    models.CellExpandParams.insert1(
        dict(cell_expand_params_name="cell-exp", footprint_nm=1000, iterations=3)
    )
    models.AnalyzeParams.insert1(dict(analyze_params_name="ana"))


def setup_pipeline(
    models, tmp_path, testdata_big, spec_pipeline, acq_name, json_file, subdir
):
    # Setup the parameters for the pipeline
    spec_acq = setup_fake_acq(models, tmp_path, acq_name, json_file)

    # Insert full pipeline specification and use it to setup processing metadata.
    spec_name = {"specification_params_name": "test-params"}
    spec = {**spec_name, **spec_pipeline}
    models.Specification.insert1(spec)
    proc = {**spec_acq, **spec_name}
    models.Processing.insert1(proc)

    # Insert fake metadata and data for everything up to stitch.
    shape_zyx = setup_fake_data(
        subdir, spec_acq, spec["tiff_stack_params_name"], models, tmp_path, testdata_big
    )

    pipeline_local.run(models)

    num_rounds = len(models.Acquisition.AcquisitionRound())
    num_channels = len(models.Acquisition.AcquisitionChannel()) // num_rounds
    num_comb_rounds = len(
        models.Acquisition.AcquisitionRound()
        & {"acquisition_round_kind": "combinatorial"}
    )
    num_comb_channels = 4 if num_comb_rounds else 0  # TODO: Find this from metadata

    return proc, shape_zyx, num_rounds, num_channels, num_comb_rounds, num_comb_channels


def check_to_registration(models, proc, num_rounds, num_channels, shape_zyx):

    assert len(models.PreprocessRound()) == num_rounds

    assert len(models.StitchRound()) == num_rounds

    assert len(models.StitchRoundConvert()) == num_rounds
    for rnd in range(num_rounds):
        query = models.StitchRoundConvert & proc & {"acquisition_round": rnd}
        assert_viz_shapes(query, "stitch_round_convert", num_channels, shape_zyx)
        assert_viz_stats(query, "stitch_round_convert", num_channels)

    assert len(models.StitchRoundViz()) == num_rounds

    assert len(models.StitchDone()) == 1
    assert len(models.StitchDone.Round()) == num_rounds

    assert len(models.StitchViz()) == 1

    assert len(models.RegisterStainRound()) == num_rounds
    for rnd in range(num_rounds):
        query = models.RegisterStainRound & proc & {"acquisition_round": rnd}
        shifts = query.fetch1("register_stain_round")
        shifts = xr.DataArray.from_dict(shifts)
        assert shifts.shape == (num_channels, 1, 1, 1, 5)
    assert len(models.RegisterStainDone()) == 1

    assert len(models.RegisterFullRound()) == num_rounds
    for rnd in range(num_rounds):
        query = models.RegisterFullRound & proc & {"acquisition_round": rnd}
        shifts = query.fetch1("register_full_round")
        shifts = xr.DataArray.from_dict(shifts)
        assert shifts.shape == (num_channels, 1, 1, 1, 3)

    assert len(models.RegisterShiftRound()) == num_rounds
    for rnd in range(num_rounds):
        path = (models.RegisterShiftRound & proc & {"acquisition_round": rnd}).fetch1(
            "register_shift_round_path"
        )
        data_reg = storage.read_array(path)
        assert data_reg.shape == (1, num_channels) + shape_zyx

    assert len(models.RegisterShiftRoundConvert()) == num_rounds
    for rnd in range(num_rounds):
        query = models.RegisterShiftRoundConvert & proc & {"acquisition_round": rnd}
        assert_viz_shapes(
            query, "register_shift_round_convert", num_channels, shape_zyx
        )
        assert_viz_stats(query, "register_shift_round_convert", num_channels)

    assert len(models.RegisterShiftRoundViz()) == num_rounds

    assert len(models.RegisterDone & proc) == 1

    assert len(models.RegisterViz & proc) == 1


def check_combinatorial(
    models,
    proc,
    api,
    num_comb_rounds,
    num_comb_channels,
    shape_zyx,
    num_features,
    detected_genes,
    num_feature_segments_join,
):
    assert len(models.RegisterComb()) == 1
    shifts = (models.RegisterComb & proc).fetch1("register_comb")
    if num_comb_rounds in {0, 1}:
        assert shifts is None
    else:
        shifts = xr.DataArray.from_dict(shifts)
        assert shifts.shape == (num_comb_rounds, num_comb_channels, 1, 1, 1, 3, 5)

    assert len(models.NormalizeRound()) == num_comb_rounds
    for rnd in range(num_comb_rounds):
        path = (models.NormalizeRound & proc & {"acquisition_round": rnd}).fetch1(
            "normalize_round_path"
        )
        data_norm = storage.read_array(path)
        assert data_norm.shape == (1, num_comb_channels) + shape_zyx

    assert len(models.NormalizeRoundConvert()) == num_comb_rounds
    for rnd in range(num_comb_rounds):
        query = models.NormalizeRoundConvert & proc & {"acquisition_round": rnd}
        assert_viz_shapes(
            query, "normalize_round_convert", num_comb_channels, shape_zyx
        )
        assert_viz_stats(query, "normalize_round_convert", num_comb_channels)

    if num_comb_rounds == 0:
        assert len(models.NormalizeDone() & proc) == 0
        assert len(models.Featurize() & proc) == 0
    else:
        assert len(models.NormalizeDone() & proc) == 1
        assert len(models.Featurize() & proc) == 1

    if num_features is not None:
        frame = api.dot_details().compute()
        assert frame.shape == (num_features, 10)

        frame = api.dot_signals().compute()
        num_feature_signals = num_features * num_comb_rounds * num_comb_channels
        assert frame.shape == (num_feature_signals, 3)

    if num_comb_rounds == 0:
        assert len(models.GeneViz() & proc) == 0
    else:
        assert len(models.GeneViz() & proc) == 1

    if detected_genes is not None:
        gene_calls = (models.GeneViz.GeneAnnotation & proc).fetch(
            "gene_annotation_call"
        )
        assert set(gene_calls) == detected_genes

    if num_feature_segments_join is not None:
        path = (models.FeatureSegmentJoin & proc).fetch1("feature_segment_join_path")
        frame = storage.read_df(path).compute()
        assert frame.shape == (num_feature_segments_join, 1)


def check_segmentation(models, proc, api, shape_zyx, num_hulls):
    nuc_seg = api.nucleus_segmentation_data()
    assert nuc_seg.shape == (1, 1) + shape_zyx
    # testqueue.check_and_purge(1)
    assert_viz_shapes(
        models.NucleusSegmentConvert & proc, "nucleus_segment_convert", 1, shape_zyx
    )

    cell_seg = api.cell_segmentation_data(expanded=False)
    assert cell_seg.shape == (1, 1) + shape_zyx
    # testqueue.check_and_purge(1)
    assert_viz_shapes(
        models.CellSegmentConvert & proc, "cell_segment_convert", 1, shape_zyx
    )

    cell_seg = api.cell_segmentation_data(expanded=True)
    assert cell_seg.shape == (1, 1) + shape_zyx
    # testqueue.check_and_purge(1)
    assert_viz_shapes(
        models.CellExpandConvert & proc, "cell_expand_convert", 1, shape_zyx
    )

    assert len(models.SegmentViz & proc) == 1

    frame = api.cells().compute()
    assert frame.shape == (num_hulls, 1)


def check_sequential(api, num_analyze_stats, num_analyze_signals):
    frame = api.stain_details().compute()
    assert frame.shape == (num_analyze_stats, 5)

    frame = api.stain_signals().compute()
    assert frame.shape == (num_analyze_signals, 5)


def check_carry_over(
    models,
    proc,
    api,
    num_rounds,
    num_channels,
    num_features_sparse,
    num_feature_sparse_segments_join,
    num_carry_over,
    num_carry_over_per_channel,
    num_carry_over_dots,
    num_corrected_labels,
):
    frame = api.sparse_dots_coords().compute()
    assert frame.shape == (num_features_sparse, 6)

    frame = api.sparse_dots_signals().compute()
    num_feature_signals_sparse = num_features_sparse * num_rounds * num_channels
    assert frame.shape == (num_feature_signals_sparse, 3)

    frame = api.sparse_dots_cell_join().compute()
    assert frame.shape == (num_feature_sparse_segments_join, 1)

    frame = api.carry_over()
    assert frame.shape == (num_carry_over, 3)

    frame = api.carry_over_per_channel()
    assert frame.shape == (num_carry_over_per_channel, 3)

    frame = api.carry_over_dots()
    assert frame.shape == (num_carry_over_dots, 13)

    round_start, round_stop, channels = (models.AnalyzeCarryOverParams & proc).fetch1(
        "analyze_carry_over_round_start",
        "analyze_carry_over_round_stop",
        "analyze_carry_over_channels",
    )
    num_carry_over_rounds = round_stop - round_start
    nchannels = len(channels)

    matrix = api.carry_over_matrix()
    assert matrix.shape == (nchannels, num_carry_over_rounds, num_carry_over_rounds)

    df_signal_corrected = api.stain_signals_corrected()
    assert df_signal_corrected.shape == (
        nchannels * num_carry_over_rounds * num_corrected_labels,
        3,
    )


def setup_fake_acq(models, tmp_path, acq_name, json_file):
    """Insert metadata for a fake acquisition."""
    acq_path = tmp_path / acq_name
    acq_path.mkdir()

    shutil.copy(json_file, acq_path)

    done_file = str(acq_path / "test.done")
    models.AcquisitionDoneFile.insert1(
        dict(acquisition_name=acq_name, acquisition_done_file=done_file)
    )
    models.Acquisition.populate()

    return {"acquisition_name": acq_name}


def setup_fake_data(
    subdir, spec_acq, tiff_stack_params_name, models, tmp_path, testdata_big
):
    # Keys for the fake data
    tiff_stack = {**spec_acq, "tiff_stack_params_name": tiff_stack_params_name}

    data_arr = storage.read_array(str(testdata_big / subdir))

    acq_rounds = models.Acquisition.AcquisitionRound() & spec_acq
    for acq_round in acq_rounds.fetch("KEY"):
        rnd = acq_round["acquisition_round"]

        prefix = str(tmp_path / "acq_rounds" / f"round_{rnd}")
        models.AcquisitionRoundPrefix.insert1(
            {**acq_round, "acquisition_round_prefix": prefix}
        )

        md_key = {
            **acq_round,
            "acquisition_round_stitch_params": (0, 0, 0),
            "acquisition_round_resolution": data_arr.attrs["resolution"],
            "acquisition_round_shape": data_arr.shape[2:],
            "acquisition_round_num_channels": data_arr.shape[1],
            "acquisition_round_dtype": data_arr.dtype.str,
            "acquisition_round_fov_len": 1,
        }
        models.AcquisitionRoundMetadata.insert1(md_key, allow_direct_insert=True)

        qa_round = {**acq_round, "raw_data_qa_round_begin_ts": datetime.utcnow()}
        models.RawDataQaRound.insert1(qa_round, allow_direct_insert=True)
        qa_round_fov = {
            **acq_round,
            "raw_data_qa_round_fov_num": -1,
            "raw_data_qa_round_fov": "",
        }
        models.RawDataQaRound.Fov.insert1(qa_round_fov, allow_direct_insert=True)

        tiff_path = tmp_path / "tiff_stack" / f"rnd{rnd}"
        tiff_stack_round_key = {
            **tiff_stack,
            "acquisition_round": rnd,
            "tiff_stack_round_path": str(tiff_path),
            "tiff_stack_round_begin_ts": datetime.utcnow(),
        }
        models.TiffStackRound().insert1(tiff_stack_round_key, allow_direct_insert=True)

        # Write fake data to tiff stack.
        data_rnd = data_arr.sel(round=rnd)
        for chn in data_rnd["channel"]:
            data_chn = data_rnd.sel(channel=chn)
            tiff_path_chn = tiff_path / f"CH_{chn.item()}" / "F0.tif"
            tiff_path_chn.parent.mkdir(parents=True)
            tifffile.imwrite(tiff_path_chn, data_chn.data)

    return data_arr.shape[2:]
