"""Tests for thin section pipeline."""

import os

import numpy as np
import pytest

from starmap.common import cloud_volume


@pytest.fixture(name='base_schema')
def fixture_base_schema():
    """Basic test database schema -- no data loaded."""
    assert os.environ['DJ_DB_PREFIX'] == 'test', 'Environment is not setup for testing'
    import pipeline_thick  # pylint: disable=import-outside-toplevel
    yield pipeline_thick
    pipeline_thick.SCHEMA.drop(force=True)


@pytest.fixture(name='schema')
def fixture_schema(base_schema, fs):  # pylint: disable=invalid-name
    """Basic test of the thin section pipeline."""

    # Create in-memory locations for intermediate and final artifacts.
    fs.create_dir('/stitched_path')
    fs.create_dir('/output_data')
    fs.create_dir('/tmp_dir')
    base_schema.Environment.insert1({'parameter': 'output_data_dir', 'value': '/output_data'})
    base_schema.Environment.insert1({'parameter': 'worker_tmp_dir', 'value': '/tmp_dir'})

    # Insert all the data for an Image Collection, including metadata.
    rnd_max = 2
    chn_max = 2
    fov_max = 3
    base_schema.ImageCollection.insert1({
        'collection_name': 'test_collection_name',
        'collection_description': '',
        'collection_complete': True,
    })
    base_schema.ImageCollectionMetadata.insert1(
        {
            'collection_name': 'test_collection_name',
            'voxel_size_z_nm': 1,
            'voxel_size_y_nm': 1,
            'voxel_size_x_nm': 1,
        },
        allow_direct_insert=True)

    for rnd in range(rnd_max):
        rnd_key = {
            'collection_name': 'test_collection_name',
            'round': rnd,
        }
        rnd_dict = {
            **rnd_key, 'round_acquisition_ts': '1970-01-01 00:00:00',
            'round_done_filename': f'{rnd}.done',
            'round_terastitcher_xml_filename': f'{rnd}.xml'
        }
        base_schema.AcquisitionRound.insert1(rnd_dict)

        for chn in range(chn_max):
            md_dict = {
                'collection_name': 'test_collection_name',
                'round': rnd,
                'channel': chn,
                'channel_description': 'dapi' if chn == chn_max - 1 else 'unknown',
                'channel_metadata': '',
            }
            base_schema.ImageCollectionMetadata.RoundMetadata.insert1(md_dict)

        for fov in range(fov_max):
            fov_key = {**rnd_key, 'fov': fov}
            fov_dict = {**fov_key, 'fov_filename': f'{rnd}_{fov}.ims'}
            base_schema.AcquisitionRound.Fov.insert1(fov_dict)

            fov_path = f'/fov_data/cv_{rnd}_{fov}'
            data = np.ones((chn_max, 4, 8, 8))
            data[:, 1:3, 3:5, 3:5] = 10
            cloud_volume.create(data, [1, 1, 1], fov_path, f'data_{rnd}_{fov}')
            cv_fov_dict = {
                **fov_key,
                'fov_path': fov_path,
            }
            base_schema.CloudVolumeFov.insert1(cv_fov_dict, allow_direct_insert=True)

    # Setup a base processing run.
    base_schema.StitchingParams.insert1({
        'stitching_params_id': 1,
        'stitching_method': 'crop',
        'stitching_displacement_x': 1,
        'stitching_displacement_y': 1,
        'stitching_displacement_z': 1,
    })
    base_schema.NucleiDetectionParams.insert1({
        'nuclei_detection_params_id': 1,
        'nuclei_detection_median_filter_size_xy': 1,
        'nuclei_detection_median_filter_size_z': 1,
        'nuclei_detection_gaussian_filter_sigma_xy': 1,
        'nuclei_detection_gaussian_filter_sigma_z': 1,
        'nuclei_detection_threshold_method': 'sigma_clipped_hysteresis',
        'nuclei_detection_clip_sigma': 4,
        'nuclei_detection_hysteresis_lo_sigma': 1,
        'nuclei_detection_hysteresis_hi_sigma': 3,
        'nuclei_detection_fill_volume': 4,
    })
    base_schema.NucleiSegmentationParams.insert1({
        'nuclei_segmentation_params_id': 1,
        'nuclei_segmentation_method': 'watershed',
        'nuclei_segmentation_maxima_method': 'local_max',
        'nuclei_segmentation_metric': 'background_distance',
        'nuclei_segmentation_footprint_xy': 1,
        'nuclei_segmentation_footprint_z': 1,
        'nuclei_segmentation_connectivity': 1,
        'nuclei_segmentation_watershed_parallel': 0,
    })
    base_schema.CellBodySegmentationParams.insert1({
        'cell_body_segmentation_params_id': 1,
        'cell_body_segmentation_method': 'constant_dilation',
        'cell_body_segmentation_dilation_size_xy': 1,
        'cell_body_segmentation_dilation_size_z': 1,
        'cell_body_segmentation_dilation_iterations': 2,
    })
    base_schema.RegistrationParams.insert1({
        'registration_params_id': 1,
        'registration_method': 'fft_translation',
        'registration_base_round': 0,
        'registration_upsample_factor': 10,
    })
    base_schema.NucleiSegmentationAnalysisParams.insert1({
        'nuclei_segmentation_analysis_params_id': 1,
        'nuclei_segmentation_analysis_min_pixel_count': 8,
    })
    base_schema.CellBodySegmentationAnalysisParams.insert1({
        'cell_body_segmentation_analysis_params_id': 1,
        'cell_body_segmentation_analysis_method': 'standard',
    })
    base_schema.CellBodySegmentationAnalysisVizParams.insert1({
        'cell_body_segmentation_analysis_viz_params_id':
        1,
        'cell_body_segmentation_analysis_viz_method':
        'cell_body_pixel_sum',
    })
    base_schema.ProcessingParams.insert1({
        'processing_params_name': 'test_processing_params',
        'stitching_params_id': 1,
        'registration_params_id': 1,
        'nuclei_detection_params_id': 1,
        'nuclei_segmentation_params_id': 1,
        'nuclei_segmentation_analysis_params_id': 1,
        'cell_body_segmentation_params_id': 1,
        'cell_body_segmentation_analysis_params_id': 1,
        'cell_body_segmentation_analysis_viz_params_id': 1,
    })
    base_schema.Processing.insert1({
        'collection_name': 'test_collection_name',
        'processing_params_name': 'test_processing_params',
    })

    # No stitching is done during testing, as it is tricky to integrate terastitcher.
    # If a new stitching algorithm is used, this may be revisited.
    # Note that this must appear after the Processing is inserted, as StitchedRound references
    # some processing parameters.
    for rnd in range(rnd_max):
        base_schema.StitchedRound.insert1(
            {
                'collection_name': 'test_collection_name',
                'round': rnd,
                'stitching_params_id': 1,
                'stitched_path': f'/stitched_path/round_{rnd}',
            },
            allow_direct_insert=True)
        # Make this round equivalent to stitching 3 FOV above
        data = np.ones((chn_max, 4, 8, 24))
        data[:, 1:3, 3:5, 3:5] = 10
        data[:, 1:3, 11:13, 11:13] = 10
        data[:, 1:3, 11:13, 11:13] = 10
        cloud_volume.create(data, [1, 1, 1], f'/stitched_path/round_{rnd}', f'data_{rnd}')

    return base_schema


def test_run(schema):
    """Run schema end-to-end."""
    schema.RegisteredRound.populate()
    schema.NucleiDetection.populate()
    schema.NucleiSegmentation.populate()
    schema.NucleiSegmentationAnalysis.populate()
    schema.CellBodySegmentation.populate()
    schema.CellBodySegmentationAnalysis.populate()
    schema.CellBodySegmentationAnalysisViz.populate()
    schema.CloudVolumeFov.populate()

    assert len(schema.RegisteredRound()) == 2
    assert len(schema.NucleiDetection()) == 1
    assert len(schema.NucleiSegmentation()) == 1
    assert len(schema.NucleiSegmentationAnalysis()) == 1
    assert len(schema.CellBodySegmentation()) == 1
    assert len(schema.CellBodySegmentationAnalysis()) == 2  # One for each round
    assert len(schema.CellBodySegmentationAnalysisViz()) == 2  # One for each round
    assert len(schema.CloudVolumeFov()) == 6  # One for each (round, fov)
