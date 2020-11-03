"""Datajoint schema for thick section starmap pipeline."""
# pylint: disable=import-outside-toplevel
import logging
import os

import dask
import datajoint as dj
import numpy as np
import xarray as xr

from starmap.constants import PROCESSED, VIZ, OUTPUT_DIRS
from starmap import io
from starmap import raw_data
from starmap import selection
from starmap import storage
from starmap import models_utils
from starmap import utils

dj.config['enable_python_native_blobs'] = True
logger = logging.getLogger(__name__)


class ThickModelsError(Exception):
    pass


def get_models():
    _, models = get_schema_and_models()
    return models


def get_schema_and_models():
    prefix = os.environ['STARMAP_DB_PREFIX']
    return get_schema_and_models_from_args(prefix, OUTPUT_DIRS)


def get_schema_and_models_from_args(prefix, dirs):
    db_name = f'{prefix}_thick'
    schema = dj.schema(db_name)

    def read_register(key):
        register_paths = (ThickModels.RegisterShiftRound & key).fetch('register_shift_round_path',
                                                                      order_by='acquisition_round')
        return storage.read_rounds(register_paths)

    class ThickModelMixin(models_utils.PathTableMixin):
        _dirs = dirs

    class ThickModels:
        @schema
        class AcquisitionDoneFile(dj.Manual):
            definition = """
            acquisition_name: varchar(30)
            ---
            acquisition_done_file: varchar(2000)
            acquisition_done_file_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class Acquisition(dj.Computed):
            definition = """
            -> AcquisitionDoneFile
            ---
            acquisition_path: varchar(2000)
            acquisition_barcode_map = NULL: blob
            acquisition_ts = CURRENT_TIMESTAMP : timestamp
            """

            class AcquisitionRound(dj.Part):
                definition = """
                -> master
                acquisition_round: int
                ---
                acquisition_round_kind: varchar(200)
                """

            class AcquisitionChannel(dj.Part):
                definition = """
                -> Acquisition.AcquisitionRound
                acquisition_channel: int
                ---
                acquisition_channel_fluorophore: varchar(200)
                acquisition_channel_encoding = NULL: varchar(200)
                acquisition_channel_display: varchar(200)
                acquisition_channel_kind: varchar(200)
                """

            def make(self, key):
                from starmap import pipeline_utils
                pipeline_utils.add_acquisition(ThickModels, key)

        @schema
        class AcquisitionRoundPrefix(dj.Manual):
            definition = """
            -> Acquisition.AcquisitionRound
            ---
            acquisition_round_prefix: varchar(2000)
            acquisition_round_prefix_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class AcquisitionRoundMetadata(dj.Computed):
            definition = """
            -> AcquisitionRoundPrefix
            ---
            acquisition_round_stitch_params: blob
            acquisition_round_metadata: blob
            acquisition_round_metadata_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                from starmap import pipeline_utils
                pipeline_utils.update_metadata_key(ThickModels, key)
                self.insert1(key)

        @schema
        class TiffStackParams(dj.Manual):
            definition = """
            tiff_stack_params_name: varchar(30)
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
                return super().key_source & (ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                self.insert1(key)

        @schema
        class TiffStackRound(dj.Computed, ThickModelMixin):
            definition = """
            -> TiffStack
            -> AcquisitionRoundMetadata
            ---
            tiff_stack_round_path: varchar(2000)

            tiff_stack_round_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.TiffStack * ThickModels.AcquisitionRoundMetadata)

            def make(self, key):
                acq_path = (ThickModels.Acquisition & key).fetch1('acquisition_path')

                arp = (ThickModels.AcquisitionRoundPrefix & key).fetch1()
                round_prefix = arp['acquisition_round_prefix']

                full_prefix = io.join(acq_path, round_prefix)

                arm = (ThickModels.AcquisitionRoundMetadata & key).fetch1()
                metadata = raw_data.ImsMetadata(*arm['acquisition_round_metadata'])

                path = self.path('tiff_stack_round_path', key, PROCESSED)
                tasks = raw_data.ims2tiff(full_prefix, metadata, path)
                dask.compute(tasks)
                key['tiff_stack_round_path'] = path
                self.insert1(key)

        @schema
        class PreprocessParams(dj.Manual):
            definition = """
            preprocess_params_name: varchar(30)
            ---
            preprocess_psf_dirname = NULL: varchar(2000)
            preprocess_depth_psf_multiplier = NULL: float
            preprocess_deconv_iters = NULL: int
            preprocess_bg_subtract = NULL: float
            """

        @schema
        class Preprocess(dj.Computed):
            definition = """
            -> TiffStack
            -> PreprocessParams
            ---
            deconvolve_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                self.insert1(key)

        @schema
        class PreprocessRound(dj.Computed, ThickModelMixin):
            definition = """
            -> Preprocess
            -> TiffStackRound
            ---
            preprocess_round_path: varchar(2000)

            preprocess_round_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                from starmap import preprocess_tiff

                path = self.path('preprocess_round_path', key, PROCESSED)
                key['preprocess_round_path'] = path

                tiff_path = (ThickModels.TiffStackRound & key).fetch1('tiff_stack_round_path')
                params = (ThickModels.PreprocessParams & key).fetch1()

                psf_path = params['preprocess_psf_dirname']
                depth_psf_multiplier = params['preprocess_depth_psf_multiplier']
                deconv_iters = params['preprocess_deconv_iters']
                bg_subtract = params['preprocess_bg_subtract']

                # TODO: Find a better way to parameterize this.
                channels = []
                query = (ThickModels.Acquisition.AcquisitionChannel & key)
                acq_channels = query.fetch(order_by='acquisition_channel')
                for acq_channel in acq_channels:
                    encoding = acq_channel['acquisition_channel_encoding']
                    if encoding not in {'DAPI', 'RNA', '', 'null', None}:
                        channels.append(acq_channel['acquisition_channel'])

                tasks = preprocess_tiff.preprocess_stack(tiff_path, channels, path, psf_path, depth_psf_multiplier,
                                                         deconv_iters, bg_subtract)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class StitchParams(dj.Manual):
            definition = """
            stitch_params_name: varchar(30)
            ---
            algorithm: varchar(200)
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
            -> Preprocess
            -> StitchParams
            ---
            stitch_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                self.insert1(key)

        @schema
        class StitchRound(dj.Computed, ThickModelMixin):
            definition = """
            -> Stitch
            -> PreprocessRound
            ---
            stitch_round_path: varchar(2000)
            stitch_round_solutions_path: varchar(2000)

            stitch_round_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Stitch * ThickModels.PreprocessRound)

            def make(self, key):
                from starmap import stitch_lib

                rnd = key['acquisition_round']

                tiff_path = (ThickModels.PreprocessRound & key).fetch1('preprocess_round_path')

                arp = (ThickModels.AcquisitionRoundPrefix & key).fetch1()
                arm = (ThickModels.AcquisitionRoundMetadata & key).fetch1()

                stitch_params = arm['acquisition_round_stitch_params']
                metadata = raw_data.ImsMetadata(*arm['acquisition_round_metadata'])

                encoding_query = ThickModels.Acquisition.AcquisitionChannel & key
                encoding, fluorophore, display, kind = encoding_query.fetch('acquisition_channel_encoding',
                                                                            'acquisition_channel_fluorophore',
                                                                            'acquisition_channel_display',
                                                                            'acquisition_channel_kind',
                                                                            order_by='acquisition_channel')
                channel_coords = {
                    'encoding': encoding,
                    'fluorophore': fluorophore,
                    'display': display,
                    'kind': kind,
                }

                path = self.path('stitch_round_path', key, PROCESSED)
                solutions_path = self.path('stitch_round_solutions_path', key, PROCESSED)
                key['stitch_round_path'] = path
                key['stitch_round_solutions_path'] = solutions_path

                params = (ThickModels.StitchParams & key).fetch1()
                del params['stitch_params_name']

                if not params.get('layout'):
                    acq_path = (ThickModels.Acquisition & key).fetch1('acquisition_path')
                    round_prefix = arp['acquisition_round_prefix']
                    full_prefix = io.join(acq_path, round_prefix)
                    params['layout'] = raw_data.extract_layout(full_prefix)

                tasks = stitch_lib.stitch_round(tiff_path,
                                                metadata,
                                                rnd,
                                                channel_coords,
                                                path,
                                                solutions_path=solutions_path,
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
            stitch_round_viz_path: varchar(2000)

            stitch_round_viz_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                in_path = (ThickModels.StitchRound & key).fetch1('stitch_round_path')
                out_path = self.path('stitch_round_viz_path', key, VIZ)
                key['stitch_round_viz_path'] = out_path
                data = storage.read_array(in_path)
                tasks = storage.write_cloud_volume(data, out_path, layer_type='image', overwrite=True)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class StitchDone(dj.Computed):
            definition = """
            -> Stitch
            ---
            stitch_limits: blob
            stitch_done_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                stitch_paths = (ThickModels.StitchRound & key).fetch('stitch_round_path', order_by='acquisition_round')
                num_stitch = len(stitch_paths)
                num_acq = len(ThickModels.Acquisition.AcquisitionRound & key)
                if num_stitch != num_acq:
                    logger.info('Stitch still in process for %s - acquired: %d, stitched: %d', key, num_acq, num_stitch)
                    return

                key['stitch_limits'] = storage.stitch_limits(stitch_paths)
                self.insert1(key)

        @schema
        class StitchVizLink(dj.Computed):
            definition = """
            -> StitchDone
            ---
            stitch_viz_link: longblob
            stitch_viz_link_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                from starmap import pipeline_utils
                key['stitch_viz_link'] = pipeline_utils.stitch_viz_link(ThickModels, key)
                self.insert1(key)

        @schema
        class RegisterCalcStainParams(dj.Manual):
            definition = """
            register_calc_stain_params_name: varchar(30)
            ---
            register_calc_stain_round_base: int
            register_calc_stain_base: varchar(200)
            register_calc_stain_upsample_factor: int
            """

        @schema
        class RegisterCalcStain(dj.Computed):
            definition = """
            -> RegisterCalcStainParams
            -> StitchDone
            ---
            register_calc_stain_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                self.insert1(key)

        @schema
        class RegisterCalcStainRound(dj.Computed, ThickModelMixin):
            definition = """
            -> RegisterCalcStain
            -> StitchRound
            ---
            register_calc_stain_round_path: varchar(2000)
            register_calc_stain_round_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.RegisterCalcStain * ThickModels.StitchRound)

            def make(self, key):
                params = (ThickModels.RegisterCalcStainParams & key).fetch1()
                round_base = params['register_calc_stain_round_base']
                stain_base = params['register_calc_stain_base']
                upsample_factor = params['register_calc_stain_upsample_factor']

                shifts_path = self.path('register_calc_stain_round_path', key, PROCESSED)
                key['register_calc_stain_round_path'] = shifts_path

                z_min, y_min, x_min = (ThickModels.StitchDone & key).fetch1('stitch_limits')
                stitch_slices = {'z': slice(z_min), 'y': slice(y_min), 'x': slice(x_min)}

                def read_array(k):
                    path = (ThickModels.StitchRound & k).fetch1('stitch_round_path')
                    return storage.read_array(path, stitch_slices)

                def sel(d):
                    d = selection.sel_coord(d, 'encoding', stain_base)
                    return d.squeeze(['round', 'channel'])

                data_stitch_full = read_array(key)
                data_stitch = sel(data_stitch_full)

                rnd_base_key = {**key, 'acquisition_round': round_base}
                data_base = sel(read_array(rnd_base_key))

                from starmap import registration_lib
                # TODO: Add attributes here
                shifts = registration_lib.calculate_shifts(data_base, data_stitch, upsample_factor)

                # Same shift for all channels.
                num_channels = len(data_stitch_full['channel'])
                shifts = xr.concat([shifts for _ in range(num_channels)], dim='channel')
                shifts['channel'] = range(num_channels)

                tasks = storage.write_array(shifts, shifts_path, overwrite=True)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class RegisterCalcCombParams(dj.Manual):
            definition = """
            register_calc_comb_params_name: varchar(30)
            ---
            register_calc_comb_channel_base: int
            register_calc_comb_upsample_factor: int
            """

        @schema
        class RegisterCalcComb(dj.Computed, ThickModelMixin):
            definition = """
            -> RegisterCalcCombParams
            -> StitchDone
            ---
            register_calc_comb_path: varchar(2000)
            register_calc_comb_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                from starmap import registration_dots

                params = (ThickModels.RegisterCalcCombParams & key).fetch1()
                channel_base = params['register_calc_comb_channel_base']
                upsample_factor = params['register_calc_comb_upsample_factor']

                z_min, y_min, x_min = (ThickModels.StitchDone & key).fetch1('stitch_limits')
                stitch_slices = {'z': slice(z_min), 'y': slice(y_min), 'x': slice(x_min)}

                query = ThickModels.Acquisition.AcquisitionRound * ThickModels.StitchRound
                comb = {'acquisition_round_kind': 'combinatorial'}
                paths = (query & key & comb).fetch('stitch_round_path', order_by='acquisition_round')

                if len(paths):
                    shifts_path = self.path('register_calc_comb_path', key, PROCESSED)
                    key['register_calc_comb_path'] = shifts_path
                    data = storage.read_rounds(paths, stitch_slices)

                    data = selection.sel_coord(data, 'encoding', 'combinatorial')
                    shifts = registration_dots.calculate_shifts(data,
                                                                chn_base=channel_base,
                                                                upsample_factor=upsample_factor)

                    tasks = storage.write_array(shifts, shifts_path, overwrite=True)
                    dask.compute(tasks)
                else:
                    key['register_calc_comb_path'] = ''

                self.insert1(key)

        @schema
        class RegisterFullParams(dj.Manual):
            definition = """
            register_full_params_name: varchar(30)
            ---
            register_full_smoothing_factor = NULL: float
            register_full_params_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class RegisterFull(dj.Computed):
            definition = """
            -> RegisterFullParams
            -> RegisterCalcComb
            -> RegisterCalcStain
            ---
            register_full_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                processing = (ThickModels.Processing * ThickModels.Specification)
                same_data = (ThickModels.RegisterCalcComb * ThickModels.RegisterCalcStain)
                return super().key_source & processing & same_data

            def make(self, key):
                self.insert1(key)

        @schema
        class RegisterFullRound(dj.Computed, ThickModelMixin):
            definition = """
            -> RegisterFull
            -> RegisterCalcStainRound
            ---
            register_full_round_path: varchar(2000)
            register_full_round_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.RegisterFull * ThickModels.RegisterCalcStainRound)

            def make(self, key):
                from starmap import registration_utils

                smoothing_factor = (ThickModels.RegisterFullParams & key).fetch1('register_full_smoothing_factor')

                # Nan are returned for NULL numerics.
                if np.isnan(smoothing_factor):
                    smoothing_factor = None

                kind = (ThickModels.Acquisition.AcquisitionRound & key).fetch1('acquisition_round_kind')

                shifts = None
                if kind == 'combinatorial':
                    # Get the first round of the combinatorial sequencing -- the comb_shifts are relative to it.
                    comb_key = {'acquisition_name': key['acquisition_name'], 'acquisition_round_kind': 'combinatorial'}
                    comb_rnds = (ThickModels.Acquisition.AcquisitionRound & comb_key).fetch(
                        'acquisition_round', order_by='acquisition_round')
                    comb_round_init = comb_rnds[0]

                    # Get the stain-based shift for the stain channels
                    path_shifts_stain = (ThickModels.RegisterCalcStainRound
                                         & key).fetch1('register_calc_stain_round_path')
                    shifts_stain = storage.read_array(path_shifts_stain)

                    # Get the stain-based shift for the first combinatorial round.
                    stain_key = {**key, 'acquisition_round': comb_round_init}
                    path_shifts_stain_comb_round_init = (ThickModels.RegisterCalcStainRound
                                                         & stain_key).fetch1('register_calc_stain_round_path')
                    shifts_stain_comb_round_init = storage.read_array(path_shifts_stain_comb_round_init)

                    # Get the full combinatorial shift matrix, which is has dims:
                    #  round x channel x z_chunk x y_chunk x x_chunk x kind x shift
                    path_comb_shifts = (ThickModels.RegisterCalcComb & key).fetch1('register_calc_comb_path')
                    shifts_comb = storage.read_array(path_comb_shifts)
                    # Select out the specific round and kind=total.
                    shifts_comb = shifts_comb.sel(round=key['acquisition_round'], kind=2)

                    # Dask does not allow in-place update, so need to break out comb/non-comb channels, and then concat.
                    comb_channels = shifts_comb['channel']
                    shifts_0 = shifts_comb + shifts_stain_comb_round_init.sel(channel=comb_channels)
                    shifts_1 = shifts_stain.drop_sel(channel=comb_channels)

                    import pdb
                    pdb.set_trace()

                    shifts = xr.concat([shifts_0, shifts_1], 'channel')
                    # Need to re-sort by channel, as concat will not sort.
                    shifts = shifts.loc[{'channel': sorted(shifts.coords['channel'].values)}]

                else:
                    stain_shifts_path = (ThickModels.RegisterCalcStainRound
                                         & key).fetch1('register_calc_stain_round_path')
                    shifts = storage.read_array(stain_shifts_path)

                shifts_path = self.path('register_full_round_path', key, PROCESSED)
                key['register_full_round_path'] = shifts_path
                smoothing_chunks = {'z_chunk': 1, 'y_chunk': -1, 'x_chunk': -1, 'shift': -1}
                shifts_smoothed = registration_utils.smooth_shifts(shifts, smoothing_chunks, smoothing_factor)
                tasks = storage.write_array(shifts_smoothed, shifts_path, overwrite=True)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class RegisterShiftParams(dj.Manual):
            definition = """
            register_shift_params_name: varchar(30)
            ---
            register_shift_depth: blob
            register_shift_interpolation_order: int
            register_shift_params_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class RegisterShift(dj.Computed):
            definition = """
            -> RegisterShiftParams
            -> RegisterFull
            ---
            register_shift_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                self.insert1(key)

        @schema
        class RegisterShiftRound(dj.Computed, ThickModelMixin):
            definition = """
            -> RegisterShift
            -> RegisterFullRound
            ---
            register_shift_round_path: varchar(2000)
            register_shift_round_viz_path: varchar(2000)
            register_shift_round_z_path: varchar(2000)
            register_shift_round_viz_z_path: varchar(2000)

            register_shift_round_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.RegisterShift * ThickModels.RegisterFullRound)

            def make(self, key):
                from starmap import registration_lib

                reg_path = self.path('register_shift_round_path', key, PROCESSED)
                viz_path = self.path('register_shift_round_viz_path', key, VIZ)
                reg_z_path = self.path('register_shift_round_z_path', key, PROCESSED)
                viz_z_path = self.path('register_shift_round_viz_z_path', key, VIZ)

                key['register_shift_round_path'] = reg_path
                key['register_shift_round_viz_path'] = viz_path
                key['register_shift_round_z_path'] = reg_z_path
                key['register_shift_round_viz_z_path'] = viz_z_path

                z_min, y_min, x_min = (ThickModels.StitchDone & key).fetch1('stitch_limits')
                stitch_slices = {'z': slice(z_min), 'y': slice(y_min), 'x': slice(x_min)}

                stitch_path = (ThickModels.StitchRound & key).fetch1('stitch_round_path')
                data_stitch = storage.read_array(stitch_path, stitch_slices)
                data_stitch = data_stitch.squeeze('round')

                params = (ThickModels.RegisterShiftParams & key).fetch1()
                depth = params['register_shift_depth']
                order = params['register_shift_interpolation_order']

                shifts_path = (ThickModels.RegisterFullRound & key).fetch1('register_full_round_path')
                shifts = storage.read_array(shifts_path)
                shifts = shifts.sel(shift=[0, 1, 2])  # z,y,x shifts (ignore error and diffphase values)

                data_reg = registration_lib.apply_shifts(data_stitch, shifts, depth, order)
                data_reg = data_reg.expand_dims('round')

                data_reg_z = utils.max_z(data_reg)

                tasks = [
                    storage.write_array(data_reg, reg_path, overwrite=True),
                    storage.write_cloud_volume(data_reg, viz_path, layer_type='image', overwrite=True),
                    storage.write_array(data_reg_z, reg_z_path, overwrite=True),
                    storage.write_cloud_volume(data_reg_z, viz_z_path, layer_type='image', overwrite=True),
                ]
                dask.compute(tasks)

                self.insert1(key)

        @schema
        class RegisterDone(dj.Computed):
            definition = """
            -> RegisterShift
            ---
            register_viz_link: longblob
            register_done_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                num_reg = len(ThickModels.RegisterShiftRound & key)
                num_acq = len(ThickModels.Acquisition.AcquisitionRound & key)
                if num_reg != num_acq:
                    logger.info('Registration still in progress -- acquired: %d, registered: %d, key=%s', num_acq,
                                num_reg, key)
                    return
                from starmap import pipeline_utils
                key['register_viz_link'] = pipeline_utils.thick_register_viz_link(ThickModels, key)
                self.insert1(key)

        # @schema
        # class NormalizeParams(dj.Manual):
        #     definition = """
        #     normalize_params_name: varchar(30)
        #     ---
        #     normalize_channel_base = NULL: int
        #     """

        # @schema
        # class Normalize(dj.Computed):
        #     definition = """
        #     -> RegisterShift
        #     -> NormalizeParams
        #     """

        #     @property
        #     def key_source(self):
        #         return super().key_source & (ThickModels.Processing * ThickModels.Specification)

        #     def make(self, key):
        #         self.insert1(key)

        # @schema
        # class NormalizeRound(dj.Computed, ThickModelMixin):
        #     definition = """
        #     -> Normalize
        #     -> RegisterShiftRound
        #     ---
        #     normalize_round_path: varchar(2000)
        #     normalize_round_viz_path: varchar(2000)

        #     normalize_round_ts = CURRENT_TIMESTAMP : timestamp
        #     """

        #     @property
        #     def key_source(self):
        #         is_comb = {'acquisition_round_kind': 'combinatorial'}
        #         return (super().key_source * ThickModels.Acquisition.AcquisitionRound) & is_comb

        #     def make(self, key):
        #         from starmap import normalization

        #         path_reg = (ThickModels.RegisterShiftRound & key).fetch1('register_shift_round_path')

        #         norm_path = self.path('normalize_round_path', key, PROCESSED)
        #         viz_path = self.path('normalize_round_viz_path', key, VIZ)

        #         key['normalize_round_path'] = norm_path
        #         key['normalize_round_viz_path'] = viz_path

        #         params = (ThickModels.NormalizeParams & key).fetch1()
        #         channel_base = params['normalize_channel_base']

        #         data_reg = storage.read_array(path_reg)
        #         data_reg = selection.sel_coord(data_reg, 'encoding', 'combinatorial')
        #         data_norm = normalization.normalize(data_reg, channel_base)

        #         tasks = [
        #             storage.write_array(data_norm, norm_path, overwrite=True),
        #             storage.write_cloud_volume(data_norm, viz_path, layer_type='image', overwrite=True),
        #         ]
        #         dask.compute(tasks)
        #         self.insert1(key)

        # @schema
        # class NormalizeDone(dj.Computed):
        #     definition = """
        #     -> Normalize
        #     ---
        #     normalize_done_ts = CURRENT_TIMESTAMP : timestamp
        #     """

        #     def make(self, key):
        #         is_comb = {'acquisition_round_kind': 'combinatorial'}
        #         num_comb = len(ThickModels.Acquisition.AcquisitionRound & key & is_comb)
        #         num_norm = len(ThickModels.NormalizeRound & key)
        #         if num_comb == num_norm:
        #             self.insert1(key)

        @schema
        class FeaturizeParams(dj.Manual):
            definition = """
            featurize_params_name: varchar(30)
            ---
            featurize_round_base: int
            featurize_depth: blob
            featurize_minmass: int
            featurize_diameter: blob
            featurize_separation: blob
            featurize_crop: blob
            """

        @schema
        class Featurize(dj.Computed, ThickModelMixin):
            definition = """
            -> RegisterDone
            -> FeaturizeParams
            ---
            featurize_coords_path: varchar(2000)
            featurize_signal_path: varchar(2000)
            featurize_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                from starmap import featurization

                featurize_coords_path = self.path('featurize_coords_path', key, PROCESSED)
                key['featurize_coords_path'] = featurize_coords_path
                featurize_signal_path = self.path('featurize_signal_path', key, PROCESSED)
                key['featurize_signal_path'] = featurize_signal_path

                params = (ThickModels.FeaturizeParams & key).fetch1()
                round_base = params['featurize_round_base']
                depth = params['featurize_depth']
                minmass = params['featurize_minmass']
                diameter = params['featurize_diameter']
                separation = params['featurize_separation']
                crop = params['featurize_crop']

                is_comb = {'acquisition_round_kind': 'combinatorial'}
                paths_reg_query = ThickModels.RegisterShiftRound * ThickModels.Acquisition.AcquisitionRound & key & is_comb
                paths_reg = paths_reg_query.fetch('register_shift_round_path', order_by='acquisition_round')
                data_reg = storage.read_rounds(paths_reg)
                data_reg = selection.sel_coord(data_reg, 'encoding', 'combinatorial')

                df_coords, df_signal = featurization.extract_features(data_reg, round_base, depth, minmass, diameter,
                                                                      separation, crop)

                tasks = [
                    storage.write_df(df_coords, featurize_coords_path),
                    storage.write_df(df_signal, featurize_signal_path),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class NucleusSegmentParams(dj.Manual):
            definition = """
            nucleus_segment_params_name: varchar(30)
            ---
            nucleus_round_base: int
            nucleus_stain_base: varchar(200)
            model_type = 'cyto' : enum("cyto", "nuclei")
            diameter: float
            depth: blob
            gpu = 1 : tinyint
            net_avg = 1 : tinyint
            tile = 1 : tinyint
            cellprob_threshold = 0 : float
            augment = 0 : tinyint
            """

        @schema
        class NucleusSegment(dj.Computed, ThickModelMixin):
            definition = """
            -> RegisterDone
            -> NucleusSegmentParams
            ---
            nucleus_segment_path: varchar(2000)
            nucleus_segment_viz_path: varchar(2000)
            nucleus_segment_z_path: varchar(2000)
            nucleus_segment_viz_z_path: varchar(2000)

            nucleus_segment_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                from starmap import segmentation_cellpose

                seg_path = self.path('nucleus_segment_path', key, PROCESSED)
                seg_z_path = self.path('nucleus_segment_z_path', key, PROCESSED)
                viz_path = self.path('nucleus_segment_viz_path', key, VIZ)
                viz_z_path = self.path('nucleus_segment_viz_z_path', key, VIZ)

                key['nucleus_segment_path'] = seg_path
                key['nucleus_segment_z_path'] = seg_z_path
                key['nucleus_segment_viz_path'] = viz_path
                key['nucleus_segment_viz_z_path'] = viz_z_path

                params = (ThickModels.NucleusSegmentParams & key).fetch1()
                round_base = params['nucleus_round_base']
                stain_base = params['nucleus_stain_base']
                del params['nucleus_segment_params_name']
                del params['nucleus_round_base']
                del params['nucleus_stain_base']

                data_reg = read_register(key)
                data_detect = data_reg.sel(round=round_base)
                data_detect = selection.sel_coord(data_detect, 'encoding', stain_base).squeeze('channel')

                data = segmentation_cellpose.segment_cellpose(data_detect, **params)
                data = data.expand_dims(['round', 'channel'])

                # TODO: Find a way to expand encoding along with channel
                data.coords['encoding'] = ('channel', [data['encoding'].item()])

                data_z = utils.max_z(data)
                tasks = [
                    storage.write_array(data, seg_path, overwrite=True),
                    storage.write_cloud_volume(data, viz_path, layer_type='segmentation', overwrite=True),
                    storage.write_array(data_z, seg_z_path, overwrite=True),
                    storage.write_cloud_volume(data_z, viz_z_path, layer_type='segmentation', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class CellSegmentParams(dj.Manual):
            definition = """
            cell_segment_params_name: varchar(30)
            ---
            cell_round_base: int
            cell_stain_base: varchar(200)
            model_type = 'cyto' : enum("cyto", "nuclei")
            diameter: float
            depth: blob
            gpu = 1 : tinyint
            net_avg = 1 : tinyint
            tile = 1 : tinyint
            cellprob_threshold = 0 : float
            augment = 0 : tinyint
            """

        # TODO: Have this go in parallel with NucleusSegment, instead of serially.
        @schema
        class CellSegment(dj.Computed, ThickModelMixin):
            definition = """
            -> NucleusSegment
            -> CellSegmentParams
            ---
            cell_segment_path: varchar(2000)
            cell_segment_viz_path: varchar(2000)
            cell_segment_z_path: varchar(2000)
            cell_segment_viz_z_path: varchar(2000)

            cell_segment_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                from starmap import segmentation_cellpose

                seg_path = self.path('cell_segment_path', key, PROCESSED)
                viz_path = self.path('cell_segment_viz_path', key, VIZ)
                seg_z_path = self.path('cell_segment_z_path', key, PROCESSED)
                viz_z_path = self.path('cell_segment_viz_z_path', key, VIZ)

                key['cell_segment_path'] = seg_path
                key['cell_segment_viz_path'] = viz_path
                key['cell_segment_z_path'] = seg_z_path
                key['cell_segment_viz_z_path'] = viz_z_path

                params = (ThickModels.CellSegmentParams & key).fetch1()
                round_base = params['cell_round_base']
                stain_base = params['cell_stain_base']
                del params['cell_segment_params_name']
                del params['cell_round_base']
                del params['cell_stain_base']

                query = (ThickModels.RegisterShiftRound & key & {'acquisition_round': round_base})
                register_path = query.fetch1('register_shift_round_path')
                data_reg = storage.read_array(register_path).squeeze('round')
                data_detect = selection.sel_coord(data_reg, 'encoding', stain_base).squeeze('channel')

                data = segmentation_cellpose.segment_cellpose(data_detect, **params)
                data = data.expand_dims(['round', 'channel'])

                # TODO: Find a way to expand encoding along with channel
                data.coords['encoding'] = ('channel', [data['encoding'].item()])

                data_z = utils.max_z(data)
                tasks = [
                    storage.write_array(data, seg_path, overwrite=True),
                    storage.write_cloud_volume(data, viz_path, layer_type='segmentation', overwrite=True),
                    storage.write_array(data_z, seg_z_path, overwrite=True),
                    storage.write_cloud_volume(data_z, viz_z_path, layer_type='segmentation', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class CellExpandParams(dj.Manual):
            definition = """
            cell_expand_params_name: varchar(30)
            ---
            footprint: blob
            iterations: int
            """

        @schema
        class CellExpand(dj.Computed, ThickModelMixin):
            definition = """
            -> CellSegment
            -> CellExpandParams
            ---
            cell_expand_path: varchar(2000)
            cell_expand_z_path: varchar(2000)
            cell_expand_viz_path: varchar(2000)
            cell_expand_viz_z_path: varchar(2000)

            cell_expand_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                from starmap import segmentation_dilation
                segment_path = (ThickModels.CellSegment & key).fetch1('cell_segment_path')

                expand_path = self.path('cell_expand_path', key, PROCESSED)
                viz_path = self.path('cell_expand_viz_path', key, VIZ)
                expand_z_path = self.path('cell_expand_z_path', key, PROCESSED)
                viz_z_path = self.path('cell_expand_viz_z_path', key, VIZ)

                key['cell_expand_path'] = expand_path
                key['cell_expand_viz_path'] = viz_path
                key['cell_expand_z_path'] = expand_z_path
                key['cell_expand_viz_z_path'] = viz_z_path

                params = (ThickModels.CellExpandParams & key).fetch1()
                del params['cell_expand_params_name']

                params['footprint'] = utils.ellipsoid(*params['footprint'])

                data_seg = storage.read_array(segment_path)
                data_seg = data_seg.squeeze(['round', 'channel'])
                data = segmentation_dilation.segment_dilation(data_seg, **params)
                data = data.expand_dims(['round', 'channel'])
                # TODO: Find a way to expand encoding along with channel
                data.coords['encoding'] = ('channel', [data['encoding'].item()])

                data_z = utils.max_z(data)
                tasks = [
                    storage.write_array(data, expand_path, overwrite=True),
                    storage.write_cloud_volume(data, viz_path, layer_type='segmentation', overwrite=True),
                    storage.write_array(data_z, expand_z_path, overwrite=True),
                    storage.write_cloud_volume(data_z, viz_z_path, layer_type='segmentation', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class SegmentVizLink(dj.Computed):
            definition = """
            -> CellExpand
            ---
            segment_viz_link: longblob
            segemtn_viz_link_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                from starmap import pipeline_utils
                key['segment_viz_link'] = pipeline_utils.thick_segment_viz_link(ThickModels, key)
                self.insert1(key)

        @schema
        class ConvexHull(dj.Computed, ThickModelMixin):
            definition = """
            -> CellExpand
            ---
            convex_hull_path: varchar(2000)
            convex_hull_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                from starmap import convex_hull

                # The depth used in this step is the depth used in segmentation, plus a little
                # extra from the cell expansion.
                depth_seg = (ThickModels.CellSegmentParams & key).fetch1('depth')
                fp_ex, iters_ex = (ThickModels.CellExpandParams & key).fetch1('footprint', 'iterations')
                depth = tuple(iters_ex * f + d for f, d in zip(fp_ex, depth_seg))

                cell_expand_path = (ThickModels.CellExpand & key).fetch1('cell_expand_path')
                convex_hull_path = self.path('convex_hull_path', key, PROCESSED)
                key['convex_hull_path'] = convex_hull_path

                cell_expand = storage.read_array(cell_expand_path)
                cell_expand = cell_expand.squeeze(['round', 'channel'])

                df_convex_hull = convex_hull.find_hulls(cell_expand, depth)
                tasks = storage.write_df(df_convex_hull, convex_hull_path)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class AnalyzeParams(dj.Manual):
            definition = """
            analyze_params_name: varchar(30)
            ---
            analyze_levels = NULL : blob
            """

        @schema
        class Analyze(dj.Computed, ThickModelMixin):
            definition = """
            -> NucleusSegment
            -> CellExpand
            -> AnalyzeParams
            ---
            analyze_signal_path: varchar(2000)
            analyze_stats_path: varchar(2000)

            analyze_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThickModels.NucleusSegment * ThickModels.CellExpand) & (
                    ThickModels.Processing * ThickModels.Specification)

            def make(self, key):
                from starmap import analysis

                nuc_seg_path = (ThickModels.NucleusSegment & key).fetch1('nucleus_segment_path')
                cell_seg_path = (ThickModels.CellExpand & key).fetch1('cell_expand_path')

                signal_path = self.path('analyze_signal_path', key, PROCESSED)
                key['analyze_signal_path'] = signal_path
                stats_path = self.path('analyze_stats_path', key, PROCESSED)
                key['analyze_stats_path'] = stats_path

                params = (ThickModels.AnalyzeParams & key).fetch1()
                del params['analyze_params_name']

                data_reg = read_register(key)
                data_nuc_seg = storage.read_array(nuc_seg_path)
                data_nuc_seg = data_nuc_seg.squeeze(['round', 'channel'])
                data_cell_seg = storage.read_array(cell_seg_path)
                data_cell_seg = data_cell_seg.squeeze(['round', 'channel'])

                df_signal, df_stats = analysis.analyze(data_reg, data_nuc_seg, data_cell_seg, **params)
                tasks = [
                    storage.write_df(df_signal, signal_path),
                    storage.write_df(df_stats, stats_path),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class Specification(dj.Manual):
            definition = """
            specification_params_name: varchar(30)
            ---
            -> [nullable] TiffStackParams
            -> [nullable] PreprocessParams
            -> [nullable] StitchParams
            -> [nullable] RegisterCalcStainParams
            -> [nullable] RegisterCalcCombParams
            -> [nullable] RegisterFullParams
            -> [nullable] RegisterShiftParams
            -> [nullable] FeaturizeParams
            -> [nullable] NucleusSegmentParams
            -> [nullable] CellSegmentParams
            -> [nullable] CellExpandParams
            -> [nullable] AnalyzeParams
            """

        @schema
        class Processing(dj.Manual):
            definition = """
            -> Acquisition
            -> Specification
            """

    return schema, ThickModels
