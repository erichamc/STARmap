"""Tests for pipeline_test.py"""
import pathlib
import uuid

import dask
import numpy as np
import pytest
import xarray as xr

from starmap import io, io_lib, storage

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
@pytest.mark.slow
def test_qa_stack_preprocess(models, testdata_big):
    acq_name = "testacq"
    prefix = "testacq_round0_2020-02-03_14.16.23"
    done_file = testdata_big / "models_test" / acq_name / (prefix + ".done")

    # Insert a set of desired processing parameters
    models.TiffStackParams().insert1(
        dict(tiff_stack_params_name="correction0", color_correction_version=0)
    )
    models.PreprocessParams().insert1(dict(preprocess_params_name="passthrough"))

    params = {
        "specification_params_name": "test-params",
        "tiff_stack_params_name": "correction0",
        "preprocess_params_name": "passthrough",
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
    models.AcquisitionRoundMetadata().populate()

    # Insert the desired processing.
    models.Processing.insert1(
        {"acquisition_name": acq_name, "specification_params_name": "test-params"}
    )

    models.RawDataQaRound.populate()
    num, arr = models.RawDataQaRound.Fov().fetch1(
        "raw_data_qa_round_fov_num", "raw_data_qa_round_fov"
    )
    arr = xr.DataArray.from_dict(arr)
    assert num == 7
    assert arr.shape == (2, 512, 512)

    with dask.config.set(scheduler="synchronous"):
        models.TiffStackRound().populate()

    models.PreprocessRound().populate()


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow
def test_pipeline_stitch_nodeconv(models, testdata_big, testqueue):
    acq_name = "testacq"
    prefix = "testacq_round0_2020-02-03_14.16.23"
    done_file = testdata_big / "models_test" / acq_name / (prefix + ".done")

    # Insert a set of desired processing parameters
    models.TiffStackParams().insert1(
        dict(tiff_stack_params_name="correction0", color_correction_version=0)
    )
    models.PreprocessParams().insert1(dict(preprocess_params_name="passthrough"))
    models.StitchParams().insert1(
        dict(
            stitch_params_name="tstitch",
            algorithm="terastitch",
            stitch_channel=0,
            chunks=(128, 512, 512),
            use_gpu=True,
        )
    )

    params = {
        "specification_params_name": "test-params",
        "tiff_stack_params_name": "correction0",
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
    models.AcquisitionRoundMetadata().populate()

    models.Processing.insert1(
        {"acquisition_name": acq_name, "specification_params_name": "test-params"}
    )

    with dask.config.set(scheduler="synchronous"):
        models.TiffStackRound().populate()

    models.PreprocessRound().populate()

    models.StitchRound().populate()

    stitch_solutions_path = (models.StitchRound & params).fetch1(
        "stitch_round_solutions_path"
    )
    xml_files = io.listdir(stitch_solutions_path)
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
    }
    assert set(xml_files) == expected_xml_files

    stitch_path = (models.StitchRound & params).fetch1("stitch_round_path")
    stitch_arr = storage.read_array(stitch_path)
    assert stitch_arr.shape == (1, 2, 55, 3992, 3985)

    models.StitchRoundConvert().populate()
    assert len(models.StitchRoundConvert & params) == 1
    testqueue.check_and_purge(2)

    models.StitchConvertDone().populate()
    assert len(models.StitchConvertDone & params) == 1

    models.StitchViz().populate()
    assert len(models.StitchViz & params) == 1

    models.StitchRoundViz().populate()
    assert len(models.StitchRoundViz & params) == 1

    models.StitchDone().populate()
    assert len(models.StitchDone & params) == 1


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow
@pytest.mark.gpu
def test_pipeline_deconvolve(models, testdata_big):
    acq_name = "testacq"
    prefix = "testacq_round0_2020-02-03_14.16.23"
    done_file = str(testdata_big / "models_test" / acq_name / (prefix + ".done"))

    psf_dir = str(TESTDATA / "psf_2channel")

    # Insert a set of desired processing parameters
    models.TiffStackParams().insert1(
        dict(tiff_stack_params_name="correction0", color_correction_version=0)
    )
    models.PreprocessParams().insert1(
        dict(
            preprocess_params_name="testpsf",
            preprocess_psf_dirname=psf_dir,
            preprocess_depth_psf_multiplier=1,
            preprocess_deconv_iters=1,
            preprocess_bg_subtract=110,
            preprocess_skip_deconv_encodings=("DAPI",),
        )
    )

    params = {
        "specification_params_name": "test-params",
        "tiff_stack_params_name": "correction0",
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
    models.AcquisitionRoundMetadata().populate()

    models.Processing.insert1(
        {"acquisition_name": acq_name, "specification_params_name": "test-params"}
    )

    with dask.config.set(scheduler="synchronous"):
        models.TiffStackRound().populate()
        models.PreprocessRound().populate()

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
