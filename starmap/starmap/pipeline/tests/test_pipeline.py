"""Tests for pipeline_test.py"""
import shutil
from datetime import datetime

import numpy as np
import pytest
import tifffile
from utils import assert_viz_shapes, assert_viz_stats

from starmap import starmap_api, pipeline, storage


@pytest.mark.slow(reason="20 seconds")
def test_single_round_combinatorial(
    schema_models, cluster_mgr, tmp_path, testdata, testdata_big
):
    schema, models = schema_models
    psf_dirname = str(testdata / "config4.ijm")
    models.PreprocessParams.insert1(
        dict(
            preprocess_params_name="preprocess",
            color_correction_version=0,
            preprocess_psf_dirname=psf_dirname,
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
        testdata_big,
        spec_pipeline,
        acq_name=acq_name,
        json_file=testdata / "single_round_combinatorial_test_config.json",
        subdir="single_round_combinatorial",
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
        num_features=618,
        num_feature_segments_join=None,
        num_gene_calls=None,
        detected_genes=None,
    )


@pytest.mark.slow(reason="45 seconds")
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
    mxrandom,
    darandom,
):
    schema, models = schema_models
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
        testdata_big,
        spec_pipeline,
        acq_name=acq_name,
        json_file=testdata / "bOt16smv2_OFC40_odt_config.json",
        subdir="bOt16smv2",
        resolution=(1000, 300, 300),
    )

    assert num_comb_rounds == 0
    assert num_comb_channels == 0

    check_to_registration(models, proc, api, num_rounds, num_channels, shape_zyx)
    check_segmentation(models, proc, api, shape_zyx, num_hulls=36)
    check_sequential(api, num_analyze_stats=92, num_analyze_signals=736)
    check_carry_over(
        models,
        proc,
        api,
        num_features_sparse=40,
        num_feature_sparse_segments_join=35,
        num_carry_over=1,
        num_carry_over_per_channel=1,
        num_carry_over_dots=10,
        num_corrected_labels=92,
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


@pytest.mark.slow(reason="4 minutes")
def test_20201028ofc200retro4v2(
    schema_models,
    cluster_mgr,
    tmp_path,
    testdata,
    testdata_big,
    random,
    mxrandom,
    darandom,
):
    schema, models = schema_models
    setup_common_spec(models, dna_rnd=7)

    psf_dirname = str(testdata / "config4.ijm")
    models.PreprocessParams.insert1(
        dict(
            preprocess_params_name="preprocess",
            preprocess_psf_dirname=psf_dirname,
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
        testdata_big,
        spec_pipeline,
        acq_name=acq_name,
        json_file=testdata / "20201028ofc200retro4v2_ofc200_bc5_t4sm_v2_config.json",
        subdir="20201028ofc200retro4v2",
        resolution=(236, 100, 100),
    )

    check_to_registration(models, proc, api, num_rounds, num_channels, shape_zyx)
    check_segmentation(models, proc, api, shape_zyx, num_hulls=209)
    check_sequential(api, num_analyze_stats=486, num_analyze_signals=1944)

    # fmt: off
    detected_genes = {
        'Bcl11b', 'Bhlhe40', 'Calb2', 'Caln1', 'Camk2d', 'Car2', 'Cck', 'Cdh13', 'Cdh2',
        'Chodl', 'Clstn2', 'Col11a1', 'Cort', 'Cox6a2', 'Cryab', 'Ctgf', 'Dcn', 'Ddah1',
        'Ddit4l', 'Dpy19l1', 'Enpp2', 'Fam19a2', 'Gad1', 'Garnl3', 'Gnal', 'Gnb4', 'Gpc6',
        'Gpd1', 'Gpr139', 'Id2', 'Igfbp4', 'Igfbp5', 'Inadl', 'Lamp5', 'Lgals1', 'Lpl',
        'Lsp1', 'Myl4', 'Necab1', 'Nell1', 'Nfia', 'Nfib', 'Nnat', 'Nr2f2', 'Ntng1',
        'Nxph1', 'Nxph4', 'Olig1', 'Pcdh11x', 'Pcdh17', 'Pcdh7', 'Pcp4', 'Pcp4l1',
        'Pdgfra', 'Pdyn', 'Penk', 'Pitpnc1', 'Ptn', 'Ptprd', 'Ptpru', 'Rasgrf2', 'Rhou',
        'Satb1', 'Serpini1', 'Shisa6', 'Slc17a7', 'Sncg', 'Sox5', 'Spon1', 'Stxbp6',
        'Sv2c', 'Tac2', 'Tenm2', 'Timp2', 'Tle4', 'Tox', 'Tshz2', 'Unc5b', 'Vwc2', 'Wnt5a',
        'Zbtb18'
    }
    # fmt: on
    check_combinatorial(
        models,
        proc,
        api,
        num_comb_rounds,
        num_comb_channels,
        shape_zyx,
        num_features=624,
        num_feature_segments_join=409,
        num_gene_calls=354,
        detected_genes=detected_genes,
    )


def setup_common_spec(models, dna_rnd):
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
        dict(
            register_full_params_name="reg-full",
            register_full_depth=(0, 30, 30),
        )
    )
    models.NucleusSegmentParams.insert1(
        dict(
            nucleus_segment_params_name="nuc-seg",
            nucleus_round_base=0,
            nucleus_stain_base="DAPI",
            model_type="cyto",
            diameter_um=10,
            fast_mode=True,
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
    testdata_big,
    spec_pipeline,
    acq_name,
    json_file,
    subdir,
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
    shape_zyx = setup_fake_data(
        subdir, spec_acq, models, tmp_path, testdata_big, resolution
    )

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

    assert len(models.StitchConvertRound()) == num_rounds
    for rnd in range(num_rounds):
        query = models.StitchConvertRound & proc & {"acquisition_round": rnd}
        assert_viz_shapes(query, "stitch_convert_round", shape_czyx)
        assert_viz_stats(query, "stitch_convert_round", num_channels)

    assert len(models.StitchViz()) == 1

    assert len(models.StitchVizRound()) == num_rounds

    assert len(models.StitchVizDone()) == 1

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
        data_reg = api.registered_data(rnd)
        assert data_reg.shape == (num_channels,) + shape_zyx

    assert len(models.RegisterFullDone & proc) == 1

    assert len(models.RegisterConvert()) == 1

    assert len(models.RegisterConvertRound()) == num_rounds
    for rnd in range(num_rounds):
        query = models.RegisterConvertRound & proc & {"acquisition_round": rnd}
        assert_viz_shapes(query, "register_convert_round", shape_czyx)
        assert_viz_stats(query, "register_convert_round", num_channels)

    assert len(models.RegisterViz & proc) == 1
    assert len(models.RegisterVizRound & proc) == num_rounds
    assert len(models.RegisterVizDone & proc) == 1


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
        df_coords = api.dot_metadata().compute()
        df_signal = api.dot_signal().compute()
        df_gene = api.dot_gene_call().compute()
        df_barcode = api.dot_barcode().compute()

        assert df_coords.shape[0] == num_features
        num_signal_rows = num_features * num_comb_rounds * num_comb_channels
        assert df_signal.shape[0] == num_signal_rows
        assert df_barcode.shape[0] == num_features * num_comb_rounds

        if num_feature_segments_join is not None:
            df_cell_join = api.dot_cell_join().compute()
            assert df_cell_join.shape[0] == num_feature_segments_join

        if num_gene_calls is not None:
            assert df_gene.shape[0] == num_gene_calls

        if detected_genes is not None:
            assert set(df_gene["gene"].unique()) == set(detected_genes)


def check_segmentation(models, proc, api, shape_zyx, num_hulls):
    nuc_seg = api.nucleus_segmentation_data()
    assert nuc_seg.shape == shape_zyx
    assert_viz_shapes(
        models.NucleusSegmentConvert & proc, "nucleus_segment_convert", shape_zyx
    )

    cell_seg = api.cell_segmentation_data(expanded=False)
    assert cell_seg.shape == shape_zyx
    assert_viz_shapes(
        models.CellSegmentConvert & proc, "cell_segment_convert", shape_zyx
    )

    cell_seg = api.cell_segmentation_data(expanded=True)
    assert cell_seg.shape == shape_zyx
    assert_viz_shapes(models.CellExpandConvert & proc, "cell_expand_convert", shape_zyx)

    assert len(models.SegmentViz & proc) == 1

    frame = api.hulls().compute()
    assert frame.shape[0] == num_hulls


def check_sequential(api, num_analyze_stats, num_analyze_signals):
    df_metadata = api.segment_metadata().compute()
    df_signal = api.segment_signal().compute()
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
    rounds, channels = models.Acquisition().sequential_encodings(proc)
    nrounds = len(rounds)
    nchannels = len(channels)

    df_coords = api.sparse_dot_metadata().compute()
    df_signal = api.sparse_dot_signal().compute()

    assert df_coords.shape[0] == num_features_sparse
    num_signal_rows = num_features_sparse * nrounds * nchannels
    assert df_signal.shape[0] == num_signal_rows

    df_cell_join = api.sparse_dot_cell_join().compute()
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


def setup_fake_data(subdir, spec_acq, models, tmp_path, testdata_big, resolution):
    data_arr = storage.read_array(str(testdata_big / "pipeline" / subdir))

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
        }
        models.AcquisitionMetadata.populate()
        models.AcquisitionRoundMetadata.insert1(md_key, allow_direct_insert=True)

        tiff_path = tmp_path / "tiff_stack" / f"rnd{rnd}"
        tiff_stack_round_key = {
            **acq_round,
            "acquisition_round": rnd,
            "tiff_stack_round_path": str(tiff_path),
            "tiff_stack_round_begin_ts": datetime.utcnow(),
        }
        models.TiffStack.populate()
        models.TiffStackRound().insert1(tiff_stack_round_key, allow_direct_insert=True)

        # Write fake data to tiff stack.
        for chn, data_chn in enumerate(data_rnd):
            tiff_path_chn = tiff_path / f"CH_{chn}" / "F0.tif"
            tiff_path_chn.parent.mkdir(parents=True)
            tifffile.imwrite(tiff_path_chn, data_chn)

    return data_arr.shape[2:]
