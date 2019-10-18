"""Script for running STARmap pipeline via Apache Beam.
"""
import argparse
import logging

import apache_beam as beam
from apache_beam.options.pipeline_options import GoogleCloudOptions
from apache_beam.options.pipeline_options import PipelineOptions
from apache_beam.options.pipeline_options import SetupOptions
from apache_beam.options.pipeline_options import StandardOptions
from apache_beam.options.pipeline_options import WorkerOptions

from starmap.common import featurization
from starmap.common import io_lib
from starmap.common import parameters
from starmap.common import processing
from starmap.common import registration


def main(chn_base, data_dir, out_dir,
         dataset, barcode_file, chn_to_dibase,
         deconv_iters, psf_set, psf_size, psf_file_list,
         use_dataflow,
         fov_params_list, pipeline_options):

    # Setup all the options needed for running the pipeline.
    # TODO: Move pipeline_options to command-line / YAML?
    pipeline_options = PipelineOptions(options=pipeline_options)
    if use_dataflow:
        # TODO: Many of these can become parameters
        pipeline_options.view_as(StandardOptions).runner = 'DataflowRunner'
        setup_options = pipeline_options.view_as(SetupOptions)
        setup_options.save_main_session = True
        setup_options.requirements_file = 'requirements.txt'
        google_cloud_options = pipeline_options.view_as(GoogleCloudOptions)
        google_cloud_options.project = 'starmap-251322'
        google_cloud_options.job_name = 'test-pipeline'
        google_cloud_options.staging_location = 'gs://starmap-dev/test/pipeline/binaries'
        google_cloud_options.temp_location = 'gs://starmap-dev/test/pipeline/tmp'
        google_cloud_options.region = 'us-central1'
    else:
        pipeline_options.view_as(StandardOptions).runner = 'DirectRunner'

    gene_to_barcode = io_lib.read_barcode_file(barcode_file)
    input_data_list = [(p['fov'], p['raw_file_list'], p['deconv_file_list']) for p in fov_params_list]

    with beam.Pipeline(options=pipeline_options) as p:
        input_data = p | 'Init Raw' >> beam.Create(input_data_list)
        deconvolved_data = input_data | 'Deconvolve' >> beam.ParDo(Deconvolve(psf_file_list, deconv_iters))
        registered_data = deconvolved_data | 'Register' >> beam.MapTuple(lambda k, v : register(chn_base, k, v))
        features = registered_data | 'Featurized' >> beam.MapTuple(lambda k, v : featurize(gene_to_barcode, chn_to_dibase, k, v))
        features | 'Write' >> beam.MapTuple(lambda k, v: write(out_dir, k, v))

class Deconvolve(beam.DoFn):
    def __init__(self, psf_file_list, deconv_iters):
        self.psfs = io_lib.read_psfs(psf_file_list)
        self.deconv_iters = deconv_iters
    def process(self, element):
        fov, raw_pattern, deconv_pattern = element
        try:
            data = io_lib.read_deconv(deconv_pattern)
        except FileNotFoundError:
            raw_data = io_lib.read_raw_ims(raw_pattern)
            data = processing.deconvolve(raw_data, self.psfs, self.deconv_iters)
            io_lib.write_deconv(data, deconv_pattern)
        yield fov, data

def register(chn_base, fov, data):
    # TODO: send out other data as additional streams
    _, _, data_reg = registration.register(data, chn_base)
    return fov, data_reg

def featurize(gene_to_barcode, chn_to_dibase, fov, data_reg):
    df_features = featurization.featurize(data_reg, gene_to_barcode, chn_to_dibase)
    return fov, df_features

def write(out_dir, fov, df_features):
    filename = f'{out_dir}/features_fov{fov:03}.h5'
    logging.info('Writing fov=%d to %s', fov, filename)
    io_lib.makedirs(out_dir, exist_ok=True)
    df_features.to_hdf(filename, 'features', mode='w')


if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y%m%d %H%M%S',
                        level=logging.INFO)
    global_params, fov_params_list, extra_args = parameters.parse_args(description='STARmap stand-alone pipeline')

    parser = argparse.ArgumentParser(description='Apache Beam Options')
    parser.add_argument('--use_dataflow', default=False, action='store_true', help='Run pipeline on dataflow')
    beam_args, pipeline_args = parser.parse_known_args(extra_args)

    main(**global_params, use_dataflow=beam_args.use_dataflow, fov_params_list=fov_params_list, pipeline_options=pipeline_args)
