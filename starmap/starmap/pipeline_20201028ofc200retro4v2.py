"""Tests for pipeline_test.py"""
import logging

from starmap import pipeline
from starmap import pipeline_local


def main():
    logging.basicConfig(level=logging.INFO,
                        format='%(asctime)s.%(msecs)03d %(levelname).4s %(filename)s:%(lineno)s %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S')
    skip_duplicates = True
    models = pipeline.get_models()
    # Initial setup of the pipeline requires:
    # - details about the acquisition (location, filenames, done files)
    # - specification of pipeline parameters
    # - processings which indicates which (acquisition, specification) pairs should be processed
    acq_key = insert_acquisition(models, skip_duplicates=skip_duplicates)
    spec_key = insert_pipeline_spec(models, skip_duplicates=skip_duplicates)
    models.Processing.insert1({**acq_key, **spec_key}, skip_duplicates=skip_duplicates)
    pipeline_local.run(models, reserve_jobs=False)


def insert_acquisition(models, skip_duplicates=False):
    acq_name = '20201028ofc200retro4v2'
    done_file = '/media/hdd0/starmap/data/raw/20201028ofc200retro4v2/20201028ofc200retro4v2_ofc200_bc5_t4sm_v2_config.done'
    prefixes = [
        '20201028ofc200retro4v2_round0_2020-10-28_06.42.45',
        '20201028ofc200retro4v2_round1_2020-10-28_12.58.02',
        '20201028ofc200retro4v2_round2_2020-10-28_19.13.05',
        '20201028ofc200retro4v2_round3_2020-10-29_01.28.50',
        '20201028ofc200retro4v2_round4_2020-10-29_23.10.55',
        '20201028ofc200retro4v2_round5_2020-10-30_06.05.39',
        '20201028ofc200retro4v2_round6_2020-10-30_12.21.06',
        '20201028ofc200retro4v2_round7_2020-11-18_17.57.32',
    ]

    acq_key = {'acquisition_name': acq_name}
    models.AcquisitionDoneFile.insert1({**acq_key, 'acquisition_done_file': done_file}, skip_duplicates=skip_duplicates)
    models.Acquisition.populate(reserve_jobs=True)
    for rnd, prefix in enumerate(prefixes):
        acq_rnd_key = {**acq_key, 'acquisition_round': rnd, 'acquisition_round_prefix': prefix}
        models.AcquisitionRoundPrefix.insert1(acq_rnd_key, skip_duplicates=skip_duplicates)
    models.AcquisitionRoundMetadata.populate(reserve_jobs=True)

    return acq_key


def insert_pipeline_spec(models, skip_duplicates=False):
    psf_dirname = '/media/hdd0/starmap/data/psf/config4.ijm'
    fov = 27

    scales_xy = {0: 1.01052, 1: 1.00200, 2: 1.00882, 3: 1.00000, 4: 1.00331}

    models.TiffStackParams().insert1(dict(tiff_stack_params_name='color-corrected',
                                          scales_xy=scales_xy,
                                          tiff_stack_fovs={fov}),
                                     skip_duplicates=skip_duplicates)
    models.PreprocessParams.insert1(dict(preprocess_params_name='deconv',
                                         preprocess_psf_dirname=psf_dirname,
                                         preprocess_depth_psf_multiplier=1,
                                         preprocess_deconv_iters=15,
                                         preprocess_bg_subtract=100),
                                    skip_duplicates=skip_duplicates)
    models.StitchParams.insert1(dict(stitch_params_name=f'fov{fov}',
                                     algorithm='adjacent',
                                     layout=[[[fov]]],
                                     chunks=(128, 512, 512)),
                                skip_duplicates=skip_duplicates)
    models.RegisterCalcStainParams.insert1(dict(register_calc_stain_params_name='stain-r0-DAPI-up1',
                                                register_calc_stain_round_base=0,
                                                register_calc_stain_base='DAPI',
                                                register_calc_stain_upsample_factor=2),
                                           skip_duplicates=skip_duplicates)
    models.RegisterCalcCombParams.insert1(dict(register_calc_comb_params_name='comb-c0-up1',
                                               register_calc_comb_channel_base=1,
                                               register_calc_comb_upsample_factor=2),
                                          skip_duplicates=skip_duplicates)
    models.RegisterFullParams.insert1(dict(register_full_params_name='nosmooth', register_full_smoothing_factor=None),
                                      skip_duplicates=skip_duplicates)
    models.RegisterShiftParams.insert1(dict(register_shift_params_name='d150-o3',
                                            register_shift_depth=(0, 150, 150),
                                            register_shift_interpolation_order=3),
                                       skip_duplicates=skip_duplicates)
    models.NormalizeParams.insert1(dict(normalize_params_name='norm1', normalize_channel_base=1),
                                   skip_duplicates=skip_duplicates)
    models.FeaturizeParams.insert1(dict(featurize_params_name='r0-100-3/5/5',
                                        featurize_depth=(0, 20, 20),
                                        featurize_minmass=100,
                                        featurize_diameter=(3, 5, 5),
                                        featurize_separation=(3, 5, 5),
                                        featurize_crop=[3, 5, 5],
                                        featurize_confidence_threshold=5),
                                   skip_duplicates=skip_duplicates)

    models.NucleusSegmentParams.insert1(dict(nucleus_segment_params_name='cellpose-120',
                                             nucleus_round_base=0,
                                             nucleus_stain_base='DAPI',
                                             model_type='cyto',
                                             diameter=120,
                                             depth=(0, 120, 120),
                                             gpu=1,
                                             net_avg=1,
                                             tile=1,
                                             cellprob_threshold=0,
                                             augment=1),
                                        skip_duplicates=skip_duplicates)

    models.CellSegmentParams.insert1(dict(cell_segment_params_name='cellpose-120',
                                          cell_round_base=7,
                                          cell_stain_base='RNA',
                                          model_type='cyto',
                                          diameter=120,
                                          depth=(0, 120, 120),
                                          gpu=1,
                                          net_avg=1,
                                          tile=1,
                                          cellprob_threshold=0,
                                          augment=1),
                                     skip_duplicates=skip_duplicates)
    models.CellExpandParams.insert1(dict(cell_expand_params_name='133-3', footprint=(1, 3, 3), iterations=3),
                                    skip_duplicates=skip_duplicates)
    models.AnalyzeParams.insert1(dict(analyze_params_name='none'), skip_duplicates=skip_duplicates)

    spec_key = dict(specification_params_name='baseline-full')
    spec_dct = dict(tiff_stack_params_name='color-corrected',
                    preprocess_params_name='deconv',
                    stitch_params_name=f'fov{fov}',
                    register_calc_stain_params_name='stain-r0-DAPI-up1',
                    register_calc_comb_params_name='comb-c0-up1',
                    register_full_params_name='nosmooth',
                    register_shift_params_name='d150-o3',
                    normalize_params_name='norm1',
                    featurize_params_name='r0-100-3/5/5',
                    nucleus_segment_params_name='cellpose-120',
                    cell_segment_params_name='cellpose-120',
                    cell_expand_params_name='133-3',
                    analyze_params_name='none')
    models.Specification.insert1({**spec_key, **spec_dct}, skip_duplicates=skip_duplicates)
    return spec_key


if __name__ == '__main__':
    main()
