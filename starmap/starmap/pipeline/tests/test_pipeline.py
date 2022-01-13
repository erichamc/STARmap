"""Tests for pipeline_test.py"""
import pathlib
import shutil
import uuid
from datetime import datetime

import numpy as np
import pytest
import tifffile
from utils import assert_viz

from starmap import pipeline, starmap_api, storage


@pytest.mark.slow(reason="20 seconds")
def test_single_round_combinatorial(
    schema_models, cluster_mgr, tmp_path, testdata, testdata_big
):
    schema, models = schema_models
    models.PreprocessParams.insert1(
        dict(
            preprocess_params_name="preprocess",
            color_correction_version=0,
            preprocess_psf_method="fiji",
            preprocess_psf_wavelengths_nm=[775, 525, 665, 445, 617],
            preprocess_psf_index_of_refraction=1.3339,
            preprocess_psf_numerical_aperture=1.2,
            preprocess_psf_diameter_um=10,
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
            register_comb_upsample_factor=1,
        )
    )
    models.RegisterStainParams.insert1(
        dict(
            register_stain_params_name="reg-stain",
            register_stain_upsample_factor=1,
        )
    )
    models.RegisterFullParams.insert1(
        dict(
            register_full_params_name="reg-full",
            register_full_depth=(0, 30, 30),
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
        preprocess_params_name="preprocess",
        stitch_params_name="stitch",
        register_stain_params_name="reg-stain",
        register_comb_params_name="reg-comb",
        register_full_params_name="reg-full",
        normalize_params_name="norm",
        featurize_params_name="featurize",
    )

    acq_name = "single_round_combinatorial"

    api = starmap_api.DataApi(acq_name, "test-params")

    (
        proc,
        shape_zyx,
        num_rounds,
        num_channels,
        num_comb_rounds,
        num_comb_channels,
    ) = setup_pipeline(
        schema,
        models,
        cluster_mgr,
        tmp_path,
        testdata_big / "single_round_combinatorial",
        spec_pipeline,
        acq_name=acq_name,
        json_file=testdata / "single_round_combinatorial_test_config.json",
        resolution=(236, 100, 100),
    )

    check_to_registration(models, proc, api, num_rounds, num_channels, shape_zyx)

    # Special check that single round has all-zero shifts.
    shifts = (models.RegisterFullRound & proc & {"acquisition_round": 0}).fetch1(
        "register_full_round_shifts"
    )
    assert np.count_nonzero(shifts) == 0

    check_combinatorial(
        models,
        proc,
        api,
        num_comb_rounds,
        num_comb_channels,
        shape_zyx,
        num_features=586,
        num_feature_segments_join=None,
        num_gene_calls=None,
        detected_genes=None,
    )


@pytest.mark.slow(reason="33 seconds")
@pytest.mark.filterwarnings(
    "ignore:No maxima survived mass- and size-based filtering:UserWarning:trackpy.feature"
)
def test_bOt16smv2(
    schema_models,
    cluster_mgr,
    tmp_path,
    testdata,
    testdata_big,
    random,
    darandom,
):
    schema, models = schema_models
    setup_common_spec(models)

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
            analyze_carry_over_min_quantile=0.6,
            analyze_carry_over_max_quantile=0.99,
        )
    )
    models.CorrectCarryOverParams.insert1(
        dict(
            correct_carry_over_params_name="corr_carry",
            correct_carry_over_max_delta=2,
            correct_carry_over_min_frac=0.02,
        )
    )

    spec_pipeline = dict(
        preprocess_params_name="preprocess",
        stitch_params_name="stitch",
        register_stain_params_name="reg-stain",
        register_comb_params_name="reg-comb",
        register_full_params_name="reg-full",
        featurize_sparse_params_name="featurize-sparse",
        analyze_carry_over_params_name="analyze-carry-over",
        nucleus_segment_params_name="nuc-seg",
        cell_segment_params_name="cell-seg",
        cell_expand_params_name="cell-exp",
        analyze_params_name="ana",
        correct_carry_over_params_name="corr_carry",
    )

    acq_name = "bOt16smv2"

    api = starmap_api.DataApi(acq_name, "test-params")

    (
        proc,
        shape_zyx,
        num_rounds,
        num_channels,
        num_comb_rounds,
        num_comb_channels,
    ) = setup_pipeline(
        schema,
        models,
        cluster_mgr,
        tmp_path,
        testdata_big / "bOt16smv2",
        spec_pipeline,
        acq_name=acq_name,
        json_file=testdata / "bOt16smv2_OFC40_odt_config.json",
        resolution=(1000, 300, 300),
    )

    assert num_comb_rounds == 0
    assert num_comb_channels == 0

    check_to_registration(models, proc, api, num_rounds, num_channels, shape_zyx)
    check_segmentation(models, proc, api, shape_zyx, num_hulls=91)
    check_sequential(api, num_analyze_stats=218, num_analyze_signals=1744)

    check_carry_over(
        models,
        proc,
        api,
        num_features_sparse=39,
        num_feature_sparse_segments_join=38,
        num_carry_over=0,  # TODO: get a sample with actual carry over
        num_carry_over_per_channel=0,
        num_carry_over_dots=2,
        num_corrected_labels=218,
    )
    check_combinatorial(
        models,
        proc,
        api,
        0,
        0,
        shape_zyx,
        num_features=None,
        num_feature_segments_join=None,
        num_gene_calls=None,
        detected_genes=None,
    )


@pytest.mark.slow(reason="220 seconds")
def test_20201028ofc200retro4v2(
    schema_models,
    cluster_mgr,
    tmp_path,
    testdata,
    testdata_big,
    random,
    darandom,
):
    schema, models = schema_models
    setup_common_spec(models)

    models.PreprocessParams.insert1(
        dict(
            preprocess_params_name="preprocess",
            preprocess_psf_method="fiji",
            preprocess_psf_wavelengths_nm=[775, 525, 665, 445, 617],
            preprocess_psf_index_of_refraction=1.3339,
            preprocess_psf_numerical_aperture=1.2,
            preprocess_psf_diameter_um=10,
            preprocess_deconv_iters=15,
            preprocess_bg_subtract=100,
        )
    )
    models.RegisterCombParams.insert1(
        dict(
            register_comb_params_name="reg-comb",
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
        preprocess_params_name="preprocess",
        stitch_params_name="stitch",
        register_stain_params_name="reg-stain",
        register_comb_params_name="reg-comb",
        register_full_params_name="reg-full",
        normalize_params_name="norm",
        featurize_params_name="featurize",
        nucleus_segment_params_name="nuc-seg",
        cell_segment_params_name="cell-seg",
        cell_expand_params_name="cell-exp",
        analyze_params_name="ana",
    )

    acq_name = "20201028ofc200retro4v2"

    api = starmap_api.DataApi(acq_name, "test-params")

    (
        proc,
        shape_zyx,
        num_rounds,
        num_channels,
        num_comb_rounds,
        num_comb_channels,
    ) = setup_pipeline(
        schema,
        models,
        cluster_mgr,
        tmp_path,
        testdata_big / "20201028ofc200retro4v2",
        spec_pipeline,
        acq_name=acq_name,
        json_file=testdata / "20201028ofc200retro4v2_ofc200_bc5_t4sm_v2_config.json",
        resolution=(236, 100, 100),
    )

    check_to_registration(models, proc, api, num_rounds, num_channels, shape_zyx)
    check_segmentation(models, proc, api, shape_zyx, num_hulls=635)
    check_sequential(api, num_analyze_stats=1336, num_analyze_signals=5344)

    # fmt: off
    detected_genes = {
        'Bcl11b', 'Bhlhe40', 'Btbd3', 'Calb2', 'Caln1', 'Camk2d', 'Cdh13', 'Cdh2', 'Chodl', 'Clstn2',
        'Col11a1', 'Cort', 'Cox6a2', 'Cryab', 'Ctgf', 'Dcn', 'Ddah1', 'Ddit4l', 'Dpy19l1', 'Enpp2', 'Fam19a2', 'Gad1',
        'Garnl3', 'Gnal', 'Gnb4', 'Gpc6', 'Gpr139', 'Id2', 'Igfbp4', 'Igfbp5', 'Inadl', 'Lgals1', 'Lpl',
        'Lsp1',  'Myl4', 'Necab1', 'Nell1', 'Nfia', 'Nfib', 'Nnat', 'Nr2f2', 'Ntng1', 'Nxph1', 'Nxph4',
        'Olig1', 'Pcdh11x', 'Pcdh17', 'Pcdh7', 'Pcp4', 'Pcp4l1', 'Pdgfra', 'Pdyn', 'Penk', 'Ptn', 'Ptprd', 'Ptprt',
        'Ptpru', 'Rasgrf2', 'Rhou', 'Satb1', 'Serpini1', 'Shisa6', 'Slc17a7', 'Sncg', 'Sox5', 'Spon1',
        'Stxbp6', 'Sv2c', 'Tac2', 'Tenm2', 'Timp2', 'Tle4', 'Tox', 'Tshz2', 'Unc5b', 'Vwc2', 'Wnt5a', 'Zbtb18'
    }
    # fmt: on
    check_combinatorial(
        models,
        proc,
        api,
        num_comb_rounds,
        num_comb_channels,
        shape_zyx,
        num_features=591,
        num_feature_segments_join=427,
        num_gene_calls=378,
        detected_genes=detected_genes,
    )


def setup_common_spec(models):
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
            register_stain_upsample_factor=2,
        )
    )
    models.RegisterFullParams.insert1(
        dict(
            register_full_params_name="reg-full",
            register_full_depth=(0, 30, 30),
        )
    )
    models.NucleusSegmentParams.insert1(
        dict(
            nucleus_segment_params_name="nuc-seg",
            model_type="cyto",
            diameter_um=10,
            fast_mode=True,
        )
    )
    models.CellSegmentParams.insert1(
        dict(
            cell_segment_params_name="cell-seg",
            diameter_um=10,
            fast_mode=True,
        )
    )
    models.CellExpandParams.insert1(
        dict(cell_expand_params_name="cell-exp", footprint_nm=1000, iterations=3)
    )
    models.AnalyzeParams.insert1(
        dict(
            analyze_params_name="ana", analyse_params_bg_subtract=(35, 100, 100, 0, 100)
        )
    )


def setup_pipeline(
    schema,
    models,
    cluster_mgr,
    tmp_path,
    data_dir,
    spec_pipeline,
    acq_name,
    json_file,
    resolution,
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
    shape_zyx = setup_fake_data(data_dir, spec_acq, models, tmp_path, resolution)

    # The topological sort order that `pipeline.populate` is not guaranteed to
    # fully complete an acquisition in less than 3 passes.

    for _ in range(3):
        pipeline.populate(schema, models, cluster_mgr)

    num_rounds = len(models.Acquisition.AcquisitionRound())
    num_channels = len(models.Acquisition.AcquisitionChannel()) // num_rounds
    num_comb_rounds = len(
        models.Acquisition.AcquisitionRound()
        & {"acquisition_round_kind": "combinatorial"}
    )
    num_comb_channels = 4 if num_comb_rounds else 0  # TODO: Find this from metadata

    return proc, shape_zyx, num_rounds, num_channels, num_comb_rounds, num_comb_channels


def check_to_registration(models, proc, api, num_rounds, num_channels, shape_zyx):
    shape_czyx = (num_channels,) + shape_zyx

    assert len(models.PreprocessRound()) == num_rounds

    assert len(models.RawDataQaRound()) == num_rounds
    # 1 QA Fov per round per channel
    assert len(models.RawDataQaRound.Fov()) == num_rounds * num_channels

    assert len(models.Stitch()) == 1
    assert len(models.StitchRound()) == num_rounds
    assert len(models.StitchDone()) == 1

    for rnd in range(num_rounds):
        data_stitch = api.stitched_dask(rnd)
        assert data_stitch.shape == (num_channels,) + shape_zyx
        assert data_stitch.dtype == np.uint16

    assert len(models.StitchConvertRound()) == num_rounds
    for rnd in range(num_rounds):
        query = models.StitchConvertRound & proc & {"acquisition_round": rnd}
        assert_viz(query, "stitch_convert_round", shape_czyx, num_channels)

    assert len(models.RegisterStain()) == 1

    assert len(models.RegisterStainRound()) == num_rounds
    for rnd in range(num_rounds):
        query = models.RegisterStainRound & proc & {"acquisition_round": rnd}
        shifts = query.fetch1("register_stain_round")
        assert shifts.shape == (1, 1, 1, 3)

    assert len(models.RegisterFull()) == 1

    assert len(models.RegisterFullRound()) == num_rounds
    for rnd in range(num_rounds):
        query = models.RegisterFullRound & proc & {"acquisition_round": rnd}
        shifts = query.fetch1("register_full_round_shifts")
        assert shifts.shape == (num_channels, 1, 1, 1, 3)
        data_reg = api.registered_dask(rnd)
        assert data_reg.shape == (num_channels,) + shape_zyx
        assert data_reg.dtype == np.uint16

    assert len(models.RegisterFullDone & proc) == 1

    assert len(models.RegisterConvert()) == 1

    assert len(models.RegisterConvertRound()) == num_rounds
    for rnd in range(num_rounds):
        query = models.RegisterConvertRound & proc & {"acquisition_round": rnd}
        assert_viz(query, "register_convert_round", shape_czyx, num_channels)


def check_combinatorial(
    models,
    proc,
    api,
    num_comb_rounds,
    num_comb_channels,
    shape_zyx,
    num_features,
    num_feature_segments_join,
    num_gene_calls,
    detected_genes,
):
    assert len(models.RegisterComb()) == 1

    referenced_comb_rounds = num_comb_rounds if num_comb_rounds > 1 else 0
    assert len(models.RegisterComb.Round()) == referenced_comb_rounds

    shifts = (models.RegisterComb & proc).fetch1("register_comb")
    if num_comb_rounds <= 1:
        assert shifts is None
    else:
        assert shifts.shape == (num_comb_rounds, num_comb_channels, 1, 1, 1, 3)

    if num_comb_rounds == 0:
        assert len(models.Normalize()) == 0
        assert len(models.NormalizeRound()) == 0
        assert len(models.NormalizeDone() & proc) == 0
        assert len(models.Featurize() & proc) == 0
    else:
        assert len(models.Normalize()) == 1
        assert len(models.NormalizeRound()) == num_comb_rounds
        for rnd in range(num_comb_rounds):
            path = (models.NormalizeRound & proc & {"acquisition_round": rnd}).fetch1(
                "normalize_round_path"
            )
            data_norm = storage.read_array(path)
            assert data_norm.shape == (num_comb_channels,) + shape_zyx
        assert len(models.NormalizeDone() & proc) == 1
        assert len(models.Featurize() & proc) == 1

    if num_features is not None:
        df_coords = api.dot_metadata()
        df_signal = api.dot_signal()
        df_gene = api.dot_gene_call()
        df_barcode = api.dot_barcode()

        assert df_coords.shape[0] == num_features
        num_signal_rows = num_features * num_comb_rounds * num_comb_channels
        assert df_signal.shape[0] == num_signal_rows
        assert df_barcode.shape[0] == num_features * num_comb_rounds

        if num_feature_segments_join is not None:
            df_cell_join = api.dot_cell_join()
            assert df_cell_join.shape[0] == num_feature_segments_join

        if num_gene_calls is not None:
            assert df_gene.shape[0] == num_gene_calls

        if detected_genes is not None:
            assert set(df_gene["gene"].unique()) == set(detected_genes)


def check_segmentation(models, proc, api, shape_zyx, num_hulls):
    nuc_seg = api.nucleus_segmentation_dask()
    assert nuc_seg.shape == shape_zyx
    assert_viz(
        models.NucleusSegmentConvert & proc, "nucleus_segment_convert", shape_zyx
    )

    cell_seg = api.cell_segmentation_dask(expanded=False)
    assert cell_seg.shape == shape_zyx
    assert_viz(models.CellSegmentConvert & proc, "cell_segment_convert", shape_zyx)

    cell_seg = api.cell_segmentation_dask(expanded=True)
    assert cell_seg.shape == shape_zyx
    assert_viz(models.CellExpandConvert & proc, "cell_expand_convert", shape_zyx)

    frame = api.hulls()
    assert frame.shape[0] == num_hulls


def check_sequential(api, num_analyze_stats, num_analyze_signals):
    df_metadata = api.segment_metadata()
    df_signal = api.segment_signal()
    assert df_metadata.shape[0] == num_analyze_stats
    assert df_signal.shape[0] == num_analyze_signals


def check_carry_over(
    models,
    proc,
    api,
    num_features_sparse,
    num_feature_sparse_segments_join,
    num_carry_over,
    num_carry_over_per_channel,
    num_carry_over_dots,
    num_corrected_labels,
):
    def sequential_encodings(key):  # Copied from pipeline.py
        comb = {"acquisition_round_kind": "combinatorial"}
        skip = [
            {"acquisition_channel_encoding": e}
            for e in pipeline.pipeline.SKIP_ENCODINGS
        ]
        rnd_query = models.Acquisition.AcquisitionRound - comb
        chn_query = models.Acquisition.AcquisitionChannel - skip

        rnds, chns = ((rnd_query & key) * chn_query).fetch(
            "acquisition_round", "acquisition_channel"
        )
        return np.unique(rnds), np.unique(chns)

    rounds, channels = sequential_encodings(proc)
    nrounds = len(rounds)
    nchannels = len(channels)

    df_coords = api.sparse_dot_metadata()
    df_signal = api.sparse_dot_signal()

    assert df_coords.shape[0] == num_features_sparse
    num_signal_rows = num_features_sparse * nrounds * nchannels
    assert df_signal.shape[0] == num_signal_rows

    df_cell_join = api.sparse_dot_cell_join()
    assert df_cell_join.shape[0] == num_feature_sparse_segments_join

    frame = api.carry_over()
    assert frame.shape[0] == num_carry_over

    frame = api.carry_over_per_channel()
    assert frame.shape[0] == num_carry_over_per_channel

    frame = api.carry_over_dots()
    assert frame.shape[0] == num_carry_over_dots

    matrix = api.carry_over_matrix()
    assert matrix.shape == (nchannels, nrounds, nrounds)

    df_signal_corrected = api.segment_signal_corrected()
    assert df_signal_corrected.shape[0] == nchannels * nrounds * num_corrected_labels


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


def setup_fake_data(data_dir, spec_acq, models, tmp_path, resolution):
    data_arr = storage.read_array(str(data_dir))

    acq_rounds = models.Acquisition.AcquisitionRound() & spec_acq
    for acq_round in acq_rounds.fetch("KEY"):
        rnd = acq_round["acquisition_round"]
        data_rnd = data_arr[rnd]

        prefix = str(tmp_path / "acq_rounds" / f"round_{rnd}")
        models.AcquisitionRoundPrefix.insert1(
            {**acq_round, "acquisition_round_prefix": prefix}
        )

        md_key = {
            **acq_round,
            "acquisition_round_stitch_params": (0, 0, 0),
            "acquisition_round_layout": [0],
            "acquisition_round_resolution": resolution,
            "acquisition_round_shape": data_arr.shape[2:],
            "acquisition_round_num_channels": data_arr.shape[1],
            "acquisition_round_dtype": data_arr.dtype.str,
            "acquisition_round_fov_len": 1,
            "acquisition_round_displacement": None,
        }
        models.AcquisitionMetadata.populate()
        models.AcquisitionRoundMetadata.insert1(md_key, allow_direct_insert=True)

        models.TiffStack.populate()
        tsr = models.TiffStackRound()
        attr = tsr.heading["tiff_stack_round_path"]
        unique_id = uuid.uuid1()
        tiff_path = tsr.external[attr.store]._make_uuid_path(unique_id)
        tiff_stack_round_key = {
            **acq_round,
            "acquisition_round": rnd,
            "tiff_stack_round_path": unique_id,
            "tiff_stack_round_begin_ts": datetime.utcnow(),
        }
        tsr.insert1(tiff_stack_round_key, allow_direct_insert=True)

        # Write fake data to tiff stack.
        for chn, data_chn in enumerate(data_rnd):
            tiff_path_chn = pathlib.Path(tiff_path) / f"CH_{chn}" / "F0.tif"
            tiff_path_chn.parent.mkdir(parents=True)
            tifffile.imwrite(tiff_path_chn, data_chn)

    return data_arr.shape[2:]
