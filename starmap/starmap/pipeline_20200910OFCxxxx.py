"""Running a partial pipeline for thick section 20200910OFCxxxx samples."""
import argparse
import glob
import logging

from starmap import pipeline
from starmap import pipeline_local


def main(acquisition):
    logging.basicConfig(level=logging.INFO,
                        format='%(asctime)s.%(msecs)03d %(levelname).4s %(filename)s:%(lineno)s %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S')
    skip_duplicates = True
    models = pipeline.get_models()
    # Initial setup of the pipeline requires:
    # - details about the acquisition (location, filenames, done files)
    # - specification of pipeline parameters
    # - processings which indicates which (acquisition, specification) pairs should be processed
    acq_key = insert_acquisition(acquisition, models, skip_duplicates=skip_duplicates)
    spec_key = insert_pipeline_spec(models, skip_duplicates=skip_duplicates)
    models.Processing.insert1({**acq_key, **spec_key}, skip_duplicates=skip_duplicates)
    pipeline_local.run(models, reserve_jobs=False)


def insert_acquisition(acq_name, models, skip_duplicates=False):
    acq_name = '20200910OFC3s1'
    done_file = glob.glob(f'/media/hdd0/starmap/data/raw/{acq_name}/{acq_name}*config.done')[0]

    acq_key = {'acquisition_name': acq_name}
    models.AcquisitionDoneFile.insert1({**acq_key, 'acquisition_done_file': done_file}, skip_duplicates=skip_duplicates)
    models.Acquisition.populate(reserve_jobs=True)

    for rnd in [0, 1]:
        rnd_done_file = glob.glob(f'/media/hdd0/starmap/data/raw/{acq_name}/{acq_name}*round{rnd}_*.done')[0]
        prefix = rnd_done_file[:-5].split('/')[-1]
        acq_rnd_key = {**acq_key, 'acquisition_round': rnd, 'acquisition_round_prefix': prefix}
        models.AcquisitionRoundPrefix.insert1(acq_rnd_key, skip_duplicates=skip_duplicates)

    models.AcquisitionRoundMetadata.populate(reserve_jobs=True)
    return acq_key


def insert_pipeline_spec(models, skip_duplicates=False):
    scales_xy = {0: 1.01052, 1: 1.00200, 2: 1.00882, 3: 1.00000, 4: 1.00331}

    models.TiffStackParams().insert1(dict(tiff_stack_params_name='color-corrected', scales_xy=scales_xy),
                                     skip_duplicates=skip_duplicates)
    models.PreprocessParams.insert1(dict(preprocess_params_name='bgsubtract-100', preprocess_bg_subtract=100),
                                    skip_duplicates=skip_duplicates)
    models.StitchParams.insert1(dict(stitch_params_name='adjacent-863',
                                     algorithm='adjacent',
                                     trim=(None, 863, 863),
                                     chunks=(128, 512, 512)),
                                skip_duplicates=skip_duplicates)
    models.RegisterStainParams.insert1(dict(register_stain_params_name='r0-DAPI-up10',
                                            register_stain_round_base=0,
                                            register_stain_base='DAPI',
                                            register_stain_upsample_factor=10),
                                       skip_duplicates=skip_duplicates)
    models.RegisterCombParams.insert1(dict(register_comb_params_name='no-comb'), skip_duplicates=skip_duplicates)
    models.RegisterFullParams.insert1(dict(register_full_params_name='no-smooth', register_full_smoothing_factor=None),
                                      skip_duplicates=skip_duplicates)
    models.RegisterShiftParams.insert1(dict(register_shift_params_name='d75-o3',
                                            register_shift_depth=(0, 75, 75),
                                            register_shift_interpolation_order=3),
                                       skip_duplicates=skip_duplicates)

    spec_key = dict(specification_params_name='20200910OFCxxxx-thick-reg-2')
    spec_dct = dict(tiff_stack_params_name='color-corrected',
                    preprocess_params_name='bgsubtract-100',
                    stitch_params_name='adjacent-863',
                    register_stain_params_name='r0-DAPI-up10',
                    register_comb_params_name='no-comb',
                    register_full_params_name='no-smooth',
                    register_shift_params_name='d75-o3')
    models.Specification.insert1({**spec_key, **spec_dct}, skip_duplicates=skip_duplicates)
    return spec_key


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--acquisition', required=True)
    args = parser.parse_args()
    main(args.acquisition)
