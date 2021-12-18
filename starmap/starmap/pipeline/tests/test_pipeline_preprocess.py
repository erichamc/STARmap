"""Tests for pipeline_test.py"""
import numpy as np
import pytest

from starmap import pipeline, storage
from starmap.utils import io_lib, os_lib


@pytest.mark.slow(reason="13 seconds")
def test_qa(schema_models, cluster_mgr, testdata_big):
    schema, models = schema_models
    acq_name = "testacq"
    prefix = "testacq_round0_2020-02-03_14.16.23"
    done_file = testdata_big / "preprocess" / acq_name / (prefix + ".done")

    # Insert metadata.
    models.AcquisitionDoneFile().insert1(
        dict(acquisition_name=acq_name, acquisition_done_file=str(done_file))
    )
    models.Acquisition().populate()
    models.AcquisitionRoundPrefix().insert1(
        dict(
            acquisition_name=acq_name,
            acquisition_round=0,
            acquisition_round_prefix=prefix,
        )
    )

    pipeline.populate(schema, models, cluster_mgr)

    chn, num, img = models.RawDataQaRound.Fov().fetch(
        "raw_data_qa_round_channel", "raw_data_qa_round_num", "raw_data_qa_round_image"
    )
    np.testing.assert_equal(chn, ["CH_0", "CH_1"])
    np.testing.assert_equal(num, ["F06.tif", "F06.tif"])
    assert img[0].shape == (512, 512)
    assert img[1].shape == (512, 512)


@pytest.mark.gpu
@pytest.mark.slow(reason="2 minutes")
def test_pipeline_stitch_nodeconv(schema_models, cluster_mgr, testdata_big):
    schema, models = schema_models
    acq_name = "testacq"
    prefix = "testacq_round0_2020-02-03_14.16.23"
    done_file = testdata_big / "preprocess" / acq_name / (prefix + ".done")

    models.PreprocessParams().insert1(
        dict(preprocess_params_name="passthrough", color_correction_version=0)
    )
    models.StitchParams().insert1(
        dict(
            stitch_params_name="tstitch",
            algorithm="terastitch",
            chunks=(128, 512, 512),
            use_gpu=True,
        )
    )

    params = {
        "specification_params_name": "test-params",
        "preprocess_params_name": "passthrough",
        "stitch_params_name": "tstitch",
    }
    models.Specification.insert1(params)

    # Insert the acquisition done file.

    models.AcquisitionDoneFile().insert1(
        dict(acquisition_name=acq_name, acquisition_done_file=str(done_file))
    )
    models.Acquisition().populate()
    models.AcquisitionRoundPrefix().insert1(
        dict(
            acquisition_name=acq_name,
            acquisition_round=0,
            acquisition_round_prefix=prefix,
        )
    )

    models.Processing.insert1(
        {"acquisition_name": acq_name, "specification_params_name": "test-params"}
    )

    # The topological sort order that `pipeline.populate` is not guaranteed to
    # fully complete an acquisition in less than 3 passes.
    for _ in range(3):
        pipeline.populate(schema, models, cluster_mgr)

    stitch_solutions_path = (models.StitchRound & params).fetch1(
        "stitch_round_solutions_path"
    )
    xml_files = os_lib.listdir(stitch_solutions_path)
    expected_xml_files = {
        "CH_0_displproj.xml",
        "CH_0_import.xml",
        "CH_0_placetiles.xml",
        "CH_0_displthres.xml",
        "CH_0_displcompute.xml",
        "CH_0.xml",
        "CH_1.xml",
        "CH_1_import.xml",
        "xml_import.xml",
        "teraconverter.txt",
    }
    assert set(xml_files) == expected_xml_files

    stitch_path = (models.StitchRound & params).fetch1("stitch_round_path")
    stitch_arr = storage.read_array(stitch_path)
    assert stitch_arr.shape == (2, 55, 3973, 3964)
    assert len(models.StitchConvertRound & params) == 1


@pytest.mark.gpu
@pytest.mark.slow(reason="40 seconds")
def test_pipeline_deconvolve(schema_models, cluster_mgr, testdata_big):
    schema, models = schema_models

    acq_name = "testacq"
    prefix = "testacq_round0_2020-02-03_14.16.23"
    done_file = str(testdata_big / "preprocess" / acq_name / (prefix + ".done"))

    # Insert a set of desired processing parameters
    models.PreprocessParams().insert1(
        dict(
            preprocess_params_name="testpsf",
            color_correction_version=0,
            preprocess_psf_method="fiji",
            preprocess_psf_wavelengths_nm=[775, 525],
            preprocess_psf_index_of_refraction=1.3339,
            preprocess_psf_numerical_aperture=1.2,
            preprocess_psf_diameter_um=8,
            preprocess_deconv_iters=1,
            preprocess_bg_subtract=110,
        )
    )

    params = {
        "specification_params_name": "test-params",
        "preprocess_params_name": "testpsf",
    }
    models.Specification.insert1(params)

    # Insert the acquisition done file.

    models.AcquisitionDoneFile().insert1(
        dict(acquisition_name=acq_name, acquisition_done_file=done_file)
    )
    models.Acquisition().populate()
    models.AcquisitionRoundPrefix().insert1(
        dict(
            acquisition_name=acq_name,
            acquisition_round=0,
            acquisition_round_prefix=prefix,
        )
    )

    models.Processing.insert1(
        {"acquisition_name": acq_name, "specification_params_name": "test-params"}
    )

    pipeline.populate(schema, models, cluster_mgr)

    tiff_path = models.TiffStackRound().fetch1("tiff_stack_round_path")
    deconv_path = models.PreprocessRound().fetch1("preprocess_round_path")

    # Round 0 (DAPI) should not be changed.
    tiff_0 = io_lib.read_tiff(tiff_path + "/CH_0/F00.tif")
    deconv_0 = io_lib.read_tiff(deconv_path + "/CH_0/F00.tif")
    np.testing.assert_equal(tiff_0, deconv_0)

    # Round 1 should have been deconvolved, and so be different.
    tiff_1 = io_lib.read_tiff(tiff_path + "/CH_1/F00.tif")
    deconv_1 = io_lib.read_tiff(deconv_path + "/CH_1/F00.tif")
    assert not np.array_equal(tiff_1, deconv_1)


@pytest.mark.gpu
@pytest.mark.slow(reason="12 seconds")
def test_pipeline_passthrough(schema_models, cluster_mgr, testdata_big):
    schema, models = schema_models

    acq_name = "testacq"
    prefix = "testacq_round0_2020-02-03_14.16.23"
    done_file = str(testdata_big / "preprocess" / acq_name / (prefix + ".done"))

    # Insert a set of desired processing parameters
    models.PreprocessParams().insert1(dict(preprocess_params_name="noop"))

    params = {
        "specification_params_name": "noop-spec",
        "preprocess_params_name": "noop",
    }
    models.Specification.insert1(params)

    # Insert the acquisition done file.

    models.AcquisitionDoneFile().insert1(
        dict(acquisition_name=acq_name, acquisition_done_file=done_file)
    )
    models.Acquisition().populate()
    models.AcquisitionRoundPrefix().insert1(
        dict(
            acquisition_name=acq_name,
            acquisition_round=0,
            acquisition_round_prefix=prefix,
        )
    )

    models.Processing.insert1(
        {"acquisition_name": acq_name, "specification_params_name": "noop-spec"}
    )

    pipeline.populate(schema, models, cluster_mgr)

    tiff_path = models.TiffStackRound().fetch1("tiff_stack_round_path")
    deconv_path = models.PreprocessRound().fetch1("preprocess_round_path")

    assert tiff_path == deconv_path


@pytest.mark.gpu
@pytest.mark.slow(reason="445 seconds")
def test_pipeline_tiff_input_stitch(schema_models, cluster_mgr, testdata_big):
    schema, models = schema_models

    acq_name = "thick_comb_20211129"
    done_file = str(testdata_big / "preprocess" / acq_name / (acq_name + ".done"))

    # Insert a set of desired processing parameters
    models.PreprocessParams().insert1(
        dict(
            preprocess_params_name="testpsf",
            color_correction_version=0,
            preprocess_psf_method="fiji",
            preprocess_psf_diameter_um=8,
            preprocess_deconv_iters=1,
            preprocess_bg_subtract=100,
        )
    )

    models.StitchParams().insert1(
        dict(
            stitch_params_name="tstitch",
            algorithm="terastitch",
            chunks=(128, 512, 512),
            use_gpu=True,
        )
    )

    params = {
        "specification_params_name": "tiff_input_stitch",
        "preprocess_params_name": "testpsf",
        "stitch_params_name": "tstitch",
    }
    models.Specification.insert1(params)

    # Insert the acquisition done file.

    models.AcquisitionDoneFile().insert1(
        dict(acquisition_name=acq_name, acquisition_done_file=done_file)
    )
    models.Acquisition().populate()
    models.AcquisitionRoundPrefix().insert1(
        dict(
            acquisition_name=acq_name,
            acquisition_round=0,
            acquisition_round_prefix="round0_20211129_163514",
        )
    )

    models.Processing.insert1(
        {"acquisition_name": acq_name, "specification_params_name": "tiff_input_stitch"}
    )

    # The topological sort order that `pipeline.populate` is not guaranteed to
    # fully complete an acquisition in less than 3 passes.
    for _ in range(3):
        pipeline.populate(schema, models, cluster_mgr)

    stitch_solutions_path = (models.StitchRound & params).fetch1(
        "stitch_round_solutions_path"
    )
    xml_files = os_lib.listdir(stitch_solutions_path)
    expected_xml_files = {
        "CH_0.xml",
        "CH_0_import.xml",
        "CH_1.xml",
        "CH_1_import.xml",
        "CH_2.xml",
        "CH_2_import.xml",
        "CH_3.xml",
        "CH_3_displcompute.xml",
        "CH_3_displproj.xml",
        "CH_3_displthres.xml",
        "CH_3_import.xml",
        "CH_3_placetiles.xml",
        "CH_4.xml",
        "CH_4_import.xml",
        "teraconverter.txt",
        "xml_import.xml",
    }
    assert set(xml_files) == expected_xml_files

    stitch_path = (models.StitchRound & params).fetch1("stitch_round_path")
    stitch_arr = storage.read_array(stitch_path)
    assert stitch_arr.shape == (5, 214, 2151, 5536)
    assert len(models.StitchConvertRound & params) == 1
