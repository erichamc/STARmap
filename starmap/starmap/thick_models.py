"""Datajoint schema for thick section starmap pipeline."""
# pylint: disable=import-outside-toplevel

import os

import dask
import datajoint as dj

from starmap.constants import PROCESSED, VIZ, OUTPUT_DIRS
from starmap import io
from starmap import raw_data
from starmap import storage
from starmap import utils
from starmap import models_utils

dj.config['enable_python_native_blobs'] = True


class ThickModelsError(Exception):
    pass


def get_models():
    prefix = os.environ['STARMAP_DB_PREFIX']
    _, models = get_schema_and_models_from_args(prefix, OUTPUT_DIRS)
    return models


def get_schema_and_models_from_args(prefix, dirs):
    db_name = f'{prefix}_thick'
    schema = dj.schema(db_name)

    class ThickModelMixin(models_utils.PathTableMixin):
        _dirs = dirs

    class ThickModels:
        @schema
        class AcquisitionDoneFile(dj.Manual):
            definition = """
            acquisition_name: varchar(32)
            ---
            acquisition_done_file: varchar(2048)
            acquisition_done_file_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class Acquisition(dj.Computed):
            definition = """
            -> AcquisitionDoneFile
            ---
            acquisition_path: varchar(2048)
            acquisition_barcode_map = NULL: blob
            acquisition_ts = CURRENT_TIMESTAMP : timestamp
            """

            class AcquisitionRound(dj.Part):
                definition = """
                -> master
                acquisition_round: int
                ---
                acquisition_round_kind: varchar(256)
                """

            class AcquisitionChannel(dj.Part):
                definition = """
                -> Acquisition.AcquisitionRound
                acquisition_channel: int
                ---
                acquisition_channel_encoding: varchar(256)
                acquisition_channel_kind = NULL: varchar(256)
                acquisition_channel_wavelength_nm = NULL: int
                """

            def make(self, key):
                from starmap import pipeline_utils
                pipeline_utils.add_acquisition(ThickModels, key)

        @schema
        class AcquisitionRoundPrefix(dj.Manual):
            definition = """
            -> Acquisition.AcquisitionRound
            ---
            acquisition_round_prefix: varchar(2048)
            acquisition_round_stitch_params: blob
            acquisition_round_metadata: blob
            acquisition_round_prefix_ts = CURRENT_TIMESTAMP : timestamp
            """

            def add_round(self, acquisition_name, rnd, round_prefix):
                from starmap import pipeline_utils
                pipeline_utils.add_acquisition_round(ThickModels, acquisition_name, rnd, round_prefix)

        @schema
        class TiffStackParams(dj.Manual):
            definition = """
            tiff_stack_params_name: varchar(32)
            ---
            scales_xy = NULL : blob
            """

        @schema
        class TiffStack(dj.Computed):
            definition = """
            -> Acquisition
            -> TiffStackParams
            ---
            tiff_stack_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Params)

            def make(self, key):
                self.insert1(key)

        @schema
        class TiffStackRound(dj.Computed, ThickModelMixin):
            definition = """
            -> TiffStack
            -> AcquisitionRoundPrefix
            ---
            tiff_stack_round_path: varchar(2048)

            tiff_stack_round_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.TiffStack * ThickModels.AcquisitionRoundPrefix)

            def make(self, key):
                acq_path = (ThickModels.Acquisition & key).fetch1('acquisition_path')

                arp = (ThickModels.AcquisitionRoundPrefix & key).fetch1()
                round_prefix = arp['acquisition_round_prefix']

                full_prefix = io.join(acq_path, round_prefix)

                metadata = raw_data.ImsMetadata(*arp['acquisition_round_metadata'])

                path = self.path('tiff_stack_round_path', key, PROCESSED)
                tasks = raw_data.ims2tiff(full_prefix, metadata, path)
                dask.compute(tasks)
                key['tiff_stack_round_path'] = path
                self.insert1(key)

        @schema
        class StitchParams(dj.Manual):
            definition = """
            stitch_params_name: varchar(32)
            ---
            algorithm: varchar(256)
            fov = NULL: int
            layout = NULL: blob
            stitch_channel = NULL: blob
            chunks: blob
            num_threads = NULL: int
            trim = NULL: blob
            use_gpu = NULL: tinyint
            """

        @schema
        class Stitch(dj.Computed):
            definition = """
            -> TiffStack
            -> StitchParams
            ---
            stitch_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Params)

            def make(self, key):
                self.insert1(key)

        @schema
        class StitchRound(dj.Computed, ThickModelMixin):
            definition = """
            -> Stitch
            -> TiffStackRound
            ---
            stitch_round_path: varchar(2048)

            stitch_round_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dirs = dirs

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Stitch * ThickModels.TiffStackRound)

            def make(self, key):
                from starmap import stitch_lib

                rnd = key['acquisition_round']

                tiff_path = (ThickModels.TiffStackRound & key).fetch1('tiff_stack_round_path')

                arp = (ThickModels.AcquisitionRoundPrefix & key).fetch1()
                stitch_params = arp['acquisition_round_stitch_params']
                metadata = raw_data.ImsMetadata(*arp['acquisition_round_metadata'])

                encoding_query = ThickModels.Acquisition.AcquisitionChannel & key
                encoding = encoding_query.fetch('acquisition_channel_encoding', order_by='acquisition_channel')

                path = self.path('stitch_round_path', key, PROCESSED)
                key['stitch_round_path'] = path

                params = (ThickModels.StitchParams & key).fetch1()
                del params['stitch_params_name']

                tasks = stitch_lib.stitch_round(tiff_path,
                                                metadata,
                                                rnd,
                                                encoding,
                                                path,
                                                stitch_params=stitch_params,
                                                overwrite=True,
                                                **params)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class StitchRoundViz(dj.Computed, ThickModelMixin):
            definition = """
            -> StitchRound
            ---
            stitch_round_viz_path: varchar(2048)

            stitch_round_viz_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dirs = dirs

            def make(self, key):
                in_path = (ThickModels.StitchRound & key).fetch1('stitch_round_path')
                out_path = self.path('stitch_round_viz_path', key, VIZ)
                key['stitch_round_viz_path'] = out_path
                data = storage.read_array(in_path)
                tasks = storage.write_cloud_volume(data, out_path, layer_type='image', overwrite=True)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class RegisterParams(dj.Manual):
            definition = """
            register_params_name: varchar(32)
            ---
            round_base: int
            stain_base: varchar(256)
            upsample_factor: int
            depth: blob
            """

        @schema
        class Register(dj.Computed, ThickModelMixin):
            definition = """
            -> Stitch
            -> RegisterParams
            ---
            register_path: varchar(2048)
            register_viz_path: varchar(2048)

            register_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dirs = dirs

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Params)

            def make(self, key):
                from starmap import registration_lib

                stitch_paths = (ThickModels.StitchRound & key).fetch('stitch_round_path', order_by='acquisition_round')
                num_stitch_paths = len(stitch_paths)
                num_acquisition_paths = len(ThickModels.Acquisition.AcquisitionRound & key)
                if num_stitch_paths != num_acquisition_paths:
                    print(
                        'Registration not proceeding until all rounds are stitched for %s - acquired: %d, stitched: %d'
                        % (key, num_acquisition_paths, num_stitch_paths))
                    return

                reg_path = self.path('register_path', key, PROCESSED)
                viz_path = self.path('register_viz_path', key, VIZ)

                key['register_path'] = reg_path
                key['register_viz_path'] = viz_path

                params = (ThickModels.RegisterParams & key).fetch1()
                del params['register_params_name']

                data_stitch = storage.read_stitch(stitch_paths)
                data_reg, shift_orig, shift_smooth = registration_lib.register(data_stitch, **params)

                tasks = [
                    storage.write_array_all([data_reg, shift_orig, shift_smooth], reg_path, overwrite=True),
                    storage.write_cloud_volume(data_reg, viz_path, layer_type='image', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class DetectVolumeParams(dj.Manual):
            definition = """
            detect_volume_params_name: varchar(32)
            ---
            round_base: int
            stain_base: varchar(256)
            """

        @schema
        class DetectVolume(dj.Computed, ThickModelMixin):
            definition = """
            -> Register
            -> DetectVolumeParams
            ---
            detect_volume_path: varchar(2048)
            detect_volume_viz_path: varchar(2048)

            detect_volume_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dirs = dirs

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Params)

            def make(self, key):
                from starmap import detection

                reg_path = (ThickModels.Register & key).fetch1('register_path')

                detect_path = self.path('detect_volume_path', key, PROCESSED)
                viz_path = self.path('detect_volume_viz_path', key, VIZ)

                key['detect_volume_path'] = detect_path
                key['detect_volume_viz_path'] = viz_path

                params = (ThickModels.DetectVolumeParams & key).fetch1()
                del params['detect_volume_params_name']

                data_reg = storage.read_array(reg_path)
                data_detect = detection.detect_volume_slice(data_reg, **params)
                tasks = [
                    storage.write_array(data_detect, detect_path, overwrite=True),
                    storage.write_cloud_volume(data_detect, viz_path, layer_type='image', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class NucleusDetectParams(dj.Manual):
            definition = """
            nucleus_detect_params_name: varchar(32)
            ---
            filter_size = NULL: blob
            gaussian_sigma = NULL: blob
            clip_sigma: blob
            hysteresis_sigma: blob
            fill_volume: int
            depth: blob
            """

        @schema
        class NucleusDetect(dj.Computed, ThickModelMixin):
            definition = """
            -> DetectVolume
            -> NucleusDetectParams
            ---
            nucleus_detect_path: varchar(2048)
            nucleus_detect_viz_path: varchar(2048)

            nucleus_detect_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dirs = dirs

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Params)

            def make(self, key):
                from starmap import detection

                detect_path = (ThickModels.DetectVolume & key).fetch1('detect_volume_path')

                nuc_path = self.path('nucleus_detect_path', key, PROCESSED)
                viz_path = self.path('nucleus_detect_viz_path', key, VIZ)

                key['nucleus_detect_path'] = nuc_path
                key['nucleus_detect_viz_path'] = viz_path

                params = (ThickModels.NucleusDetectParams & key).fetch1()
                del params['nucleus_detect_params_name']
                detect_volume = storage.read_array(detect_path)
                data = detection.detect(detect_volume, **params)

                tasks = [
                    storage.write_array(data, nuc_path, overwrite=True),
                    storage.write_cloud_volume(data, viz_path, layer_type='segmentation', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class NucleusSegmentParams(dj.Manual):
            definition = """
            nucleus_segment_params_name: varchar(32)
            ---
            segment_filter_size = NULL: blob
            segment_gaussian_sigma = NULL: blob
            maxima_method = NULL: varchar(255)
            maxima_footprint = NULL: blob
            watershed_connectivity = NULL: blob
            watershed_metric = NULL: varchar(255)

            model_type = NULL: enum("cyto", "nuclei")
            depth: blob
            gpu = NULL: tinyint
            net_avg = NULL: tinyint
            tile = NULL: tinyint
            model_dir = NULL: varchar(2048)
            cellprob_threshold = NULL: float
            nucleus_segment_algorithm: enum("heurestic", "cellpose")
            """

        @schema
        class NucleusSegment(dj.Computed, ThickModelMixin):
            definition = """
            -> NucleusDetect
            -> NucleusSegmentParams
            ---
            nucleus_segment_path: varchar(2048)
            nucleus_segment_viz_path: varchar(2048)

            nucleus_segment_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dirs = dirs

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Params)

            def make(self, key):
                from starmap import segmentation_cellpose
                from starmap import segmentation_heurestic

                detect_path = (ThickModels.DetectVolume & key).fetch1('detect_volume_path')

                nuc_path = self.path('nucleus_segment_path', key, PROCESSED)
                viz_path = self.path('nucleus_segment_viz_path', key, VIZ)

                key['nucleus_segment_path'] = nuc_path
                key['nucleus_segment_viz_path'] = viz_path

                params = (ThickModels.NucleusSegmentParams & key).fetch1()
                algorithm = params['nucleus_segment_algorithm']
                del params['nucleus_segment_params_name']
                del params['nucleus_segment_algorithm']

                data_detect = storage.read_array(detect_path)
                if algorithm == 'cellpose':
                    data = segmentation_cellpose.segment_cellpose(data_detect, **params)
                else:
                    nucleus_mask_path = (ThickModels.NucleusDetect & key).fetch1('nucleus_detect_path')
                    data_mask = storage.read_array(nucleus_mask_path)
                    params['maxima_footprint'] = utils.ellipsoid(*params['maxima_footprint'])
                    params['watershed_connectivity'] = utils.ellipsoid(*params['watershed_connectivity'])
                    data = segmentation_heurestic.segment_heurestic(data_detect, data_mask, **params)

                tasks = [
                    storage.write_array(data, nuc_path, overwrite=True),
                    storage.write_cloud_volume(data, viz_path, layer_type='segmentation', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class CellBodySegmentParams(dj.Manual):
            definition = """
            cell_body_segment_params_name: varchar(32)
            ---
            footprint: blob
            iterations: int
            """

        @schema
        class CellBodySegment(dj.Computed, ThickModelMixin):
            definition = """
            -> NucleusSegment
            -> CellBodySegmentParams
            ---
            cell_body_segment_path: varchar(2048)
            cell_body_segment_viz_path: varchar(2048)

            cell_body_segment_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dirs = dirs

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Params)

            def make(self, key):
                from starmap import segmentation_dilation
                nucleus_segment_path = (ThickModels.NucleusSegment & key).fetch1('nucleus_segment_path')

                cb_path = self.path('cell_body_segment_path', key, PROCESSED)
                viz_path = self.path('cell_body_segment_viz_path', key, VIZ)

                key['cell_body_segment_path'] = cb_path
                key['cell_body_segment_viz_path'] = viz_path

                params = (ThickModels.CellBodySegmentParams & key).fetch1()
                del params['cell_body_segment_params_name']
                params['footprint'] = utils.ellipsoid(*params['footprint'])

                data_nuc_seg = storage.read_array(nucleus_segment_path)
                data = segmentation_dilation.segment_dilation(data_nuc_seg, **params)

                tasks = [
                    storage.write_array(data, cb_path, overwrite=True),
                    storage.write_cloud_volume(data, viz_path, layer_type='segmentation', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class AnalyzeParams(dj.Manual):
            definition = """
            analyze_params_name: varchar(32)
            """

        @schema
        class Analyze(dj.Computed, ThickModelMixin):
            definition = """
            -> CellBodySegment
            -> AnalyzeParams
            ---
            analyze_path: varchar(2048)

            analyze_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dirs = dirs

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Params)

            def make(self, key):
                from starmap import analysis

                reg_path = (ThickModels.Register & key).fetch1('register_path')
                nuc_seg_path = (ThickModels.NucleusSegment & key).fetch1('nucleus_segment_path')
                cb_seg_path = (ThickModels.CellBodySegment & key).fetch1('cell_body_segment_path')

                path = self.path('analyze_path', key, PROCESSED)
                key['analyze_path'] = path

                params = (ThickModels.AnalyzeParams & key).fetch1()
                del params['analyze_params_name']

                data_reg = storage.read_array(reg_path)
                data_nuc_seg = storage.read_array(nuc_seg_path)
                data_cb_seg = storage.read_array(cb_seg_path)

                dfs_analysis = analysis.analyze(data_reg, data_nuc_seg, data_cb_seg, **params)
                tasks = storage.write_df_all(dfs_analysis, path, overwrite=True)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class Params(dj.Manual):
            definition = """
            -> TiffStackParams
            -> StitchParams
            -> RegisterParams
            -> DetectVolumeParams
            -> NucleusDetectParams
            -> NucleusSegmentParams
            -> CellBodySegmentParams
            -> AnalyzeParams
            """

        @schema
        class Processing(dj.Manual):
            definition = """
            -> Acquisition
            -> Params
            """

    return schema, ThickModels
