import datajoint as dj
dj.config['enable_python_native_blobs'] = True


def get_schema(prefix):
    db_name = f'{prefix}_thick'
    schema = dj.schema(db_name)

    class ThickModels:
        @schema
        class Acquisition(dj.Manual):
            definition = """
            acquisition_name: varchar(256)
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

        @schema
        class AcquisitionRoundPrefix(dj.Manual):
            definition = """
            -> Acquisition.AcquisitionRound
            ---
            acquisition_round_prefix: varchar(2048)
            """

        @schema
        class StitchParams(dj.Manual):
            definition = """
            stitch_params_name: varchar(256)
            ---
            algorithm: varchar(256)
            fov = NULL: int
            layout = NULL: blob
            stitch_channel = NULL: blob
            tiff_shape = NULL: blob
            num_threads = NULL: int
            worker_tmp = NULL: varchar(2048)
            trim_x = NULL: blob
            trim_y = NULL: blob
            trim_z = NULL: blob
            use_gpu = NULL: tinyint
            """

        @schema
        class Stitch(dj.Manual):
            definition = """
            -> Acquisition
            -> StitchParams
            """

        @schema
        class StitchRound(dj.Manual):
            definition = """
            -> Stitch
            stitch_round: int
            ---
            stitch_round_key: int auto_increment unique
            """

        @schema
        class StitchRoundData(dj.Manual):
            definition = """
            -> StitchRound
            ---
            stitch_round_data_prefix: varchar(2048)
            stitch_round_data_encodings: blob
            stitch_round_data_path: varchar(2048)
            stitch_round_data_params: blob
            """

            def make(self, key):
                rnd = key['stitch_round']

                prefix_query = ThickModels.AcquisitionRoundPrefix & key & {'acquisition_round': rnd}
                prefix = prefix_query.fetch1('acquisition_round_prefix')

                encoding_query = ThickModels.Acquisition.AcquisitionChannel & key & {'acquisition_round': rnd}
                encodings = encoding_query.fetch('acquisition_channel_encoding', order_by='acquisition_channel')

                params = (ThickModels.StitchParams & key).fetch1()
                del params['stitch_params_name']

                stitch_round_key = (ThickModels.StitchRound & key).fetch1('stitch_round_key')
                path = f'gs://starmap-processing/data/{self.database}/{self.table_name}/{stitch_round_key:06d}'

                key['stitch_round_data_prefix'] = prefix
                key['stitch_round_data_encodings'] = encodings
                key['stitch_round_data_path'] = path
                key['stitch_round_data_params'] = params
                self.insert1(key)

        @schema
        class StitchViz(dj.Manual):
            definition = """
            -> Stitch
            """

        @schema
        class StitchVizRound(dj.Manual):
            definition = """
            -> StitchViz
            stitch_viz_round: int
            ---
            stitch_viz_round_key: int auto_increment unique
            """

        @schema
        class StitchVizRoundData(dj.Manual):
            definition = """
            -> StitchVizRound
            ---
            stitch_round_data_in_path: varchar(2048)
            stitch_round_data_path: varchar(2048)
            """

            def make(self, key):
                rnd = key['stitch_viz_round']

                in_path_query = ThickModels.StitchRoundData & key & {'stitch_round': rnd}
                in_path = in_path_query.fetch1('stitch_round_data_path')

                path_key = (ThickModels.StitchVizRound & key).fetch1('stitch_viz_round_key')
                path = f'gs://starmap-processing/data/{self.database}/{self.table_name}/{path_key:06d}'

                key['stitch_round_data_in_path'] = in_path
                key['stitch_round_data_path'] = path
                self.insert1(key)

        @schema
        class RegisterParams(dj.Manual):
            definition = """
            register_params_name: varchar(256)
            ---
            round_base: int
            stain_base: varchar(256)
            upsample_factor: int
            depth_xy: int
            """

        @schema
        class Register(dj.Manual):
            definition = """
            -> Stitch
            -> RegisterParams
            ---
            register_key: int auto_increment unique
            """

        @schema
        class RegisterData(dj.Manual):
            definition = """
            -> Register
            ---
            register_stitch_paths: blob
            register_path: varchar(2048)
            register_params: blob
            """

            def make(self, key):
                stitch_paths = (ThickModels.StitchRoundData & key).order_by('stitch_round')

                path_key = (ThickModels.Register & key).fetch1('register_key')
                path = f'gs://starmap-processing/data/{self.database}/{self.table_name}/{path_key:06d}'

                params = (ThickModels.RegisterParams & key).fetch1()
                del params['register_params_name']

                key['register_stitch_paths'] = stitch_paths
                key['register_path'] = path
                key['params'] = params

                self.insert1(key)

        @schema
        class NucleusDetectParams(dj.Manual):
            definition = """
            nucleus_detect_params_name: varchar(256)
            ---
            round_base: int
            stain_base: varchar(256)
            filter_size = NULL: blob
            gaussian_sigma = NULL: blob
            clip_sigma: blob
            hysteresis_sigma: blob
            fill_volume: int
            depth: blob
            """

        @schema
        class NucleusDetect(dj.Manual):
            definition = """
            -> Register
            -> NucleusDetectParams
            """

        @schema
        class NucleusSegmentParams(dj.Manual):
            definition = """
            nucleus_segment_params_name: varchar(256)
            ---
            maxima_method: varchar(256)
            maxima_footprint: blob
            watershed_connectivity: blob
            watershed_metric: varchar(256)
            """

        @schema
        class NucleusSegment(dj.Manual):
            definition = """
            -> NucleusDetect
            -> NucleusSegmentParams
            """

        @schema
        class CellBodySegmentParams(dj.Manual):
            definition = """
            cell_body_segment_params_name: varchar(256)
            ---
            footprint: blob
            iterations: int
            """

        @schema
        class CellBodySegment(dj.Manual):
            definition = """
            -> NucleusSegment
            -> CellBodySegmentParams
            """

        @schema
        class AnalyzeParams(dj.Manual):
            definition = """
            analyze_params_name: varchar(256)
            """

        @schema
        class Analyze(dj.Manual):
            definition = """
            -> CellBodySegment
            -> AnalyzeParams
            """

    return schema, ThickModels


def add_acquisition(models, name, path, schema):
    models.Acquisition.insert1(
        dict(acquisition_name=name, acquisition_path=path, acquisition_barcode_map=schema.get('barcode_map')))

    for rnd, round_info in enumerate(schema['rounds']):
        models.Acquisition.AcquisitionRound.insert1(
            dict(acquisition_name=name, acquisition_round=rnd, acquisition_round_kind=round_info['kind']))
        for channel, channel_info in enumerate(round_info['channels']):
            models.Acquisition.AcquisitionChannel.insert1(
                dict(acquisition_name=name,
                     acquisition_round=rnd,
                     acquisition_channel=channel,
                     acquisition_channel_kind=channel_info.get('kind'),
                     acquisition_channel_wavelength_nm=channel_info.get('wavelength_nm'),
                     acquisition_channel_encoding=channel_info.get('encoding')))
