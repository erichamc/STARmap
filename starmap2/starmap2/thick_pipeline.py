"""Metadata interface for thin section pipeline."""
import json
import os

import numpy as np

from starmap2 import pipeline_utils as putils
from starmap2 import analysis, barcode, detection, io, raw_data, registration_lib, segmentation, stitch_lib, storage, viewer
from starmap2.thick_models import *  # pylint: disable=wildcard-import, unused-wildcard-import


class ThickPipelineError(Exception):
    pass


def recreate_db(db_name, instance_url=None):
    return putils.recreate_db(Metadata, db_name, instance_url)


class AcquisitionApi(putils.ProcessedApi):
    def __init__(self, db_engine):
        super().__init__(db_engine, Acquisition, None)

    def create(self, name, dirname):
        with putils.session_scope(self.db_engine) as sess:
            raw_data_path = raw_data.RawDataPath(dirname, round_names=None)
            fname_schema = raw_data_path.fname_schema()
            raw_schema = json.load(io.fopen(fname_schema, 'r'))
            schema = barcode.normalize_schema(raw_schema)

            acq = Acquisition(name=name, path=dirname, barcode_map=schema.get('barcode_map'))

            for rnd, round_info in enumerate(schema['rounds']):
                acq_round = AcquisitionRound(rnd=rnd, kind=round_info['kind'])

                for channel, channel_info in enumerate(round_info['channels']):
                    acq_channel = AcquisitionChannel(channel=channel,
                                                     wavelength_nm=channel_info.get('wavelength_nm'),
                                                     encoding=channel_info.get('encoding'))
                    acq_round.channels.append(acq_channel)
                acq.rounds.append(acq_round)
            sess.add(acq)
            sess.commit()
            return acq.key

    def round_prefix_add(self, key, rnd, prefix):
        with putils.session_scope(self.db_engine) as sess:
            acquisition = sess.query(Acquisition).get(key)
            acq_round = acquisition.get_round(rnd)
            if acq_round.prefix is not None:
                raise ThickPipelineError('Cannot overwrite existing prefix: %s' % acq_round.prefix)
            acq_round.prefix = io.join(acquisition.path, prefix)


class ThickPipeline:
    def __init__(self, db_name=None, db_engine=None):
        if db_name is None and db_engine is None:
            raise ThickPipelineError('Must specify one of db_name and db_engine')
        if db_name is not None and db_engine is not None:
            raise ThickPipelineError('Cannot specify both db_name and db_engine')

        if db_engine:
            self.db_engine = db_engine
        else:
            db_url = putils._db_url(db_name)
            self.db_engine = putils.create_engine(db_url)

        self.acquisition = AcquisitionApi(self.db_engine)

        self.stitch_params = putils.ParamsApi(self.db_engine, StitchParams)
        self.stitch = putils.ProcessedRoundApi(self.db_engine, Stitch, StitchParams)

        self.stitch_round = putils.SimpleApi(self.db_engine, StitchRound)

        self.stitch_viz_params = putils.ParamsApi(self.db_engine, StitchVizParams)
        self.stitch_viz = putils.ProcessedRoundApi(self.db_engine, StitchViz, StitchVizParams)

        self.stitch_viz_round = putils.SimpleApi(self.db_engine, StitchVizRound)

        self.register_params = putils.ParamsApi(self.db_engine, RegisterParams)
        self.register = putils.ProcessedApi(self.db_engine, Register, RegisterParams)

        self.register_viz = putils.SimpleApi(self.db_engine, RegisterViz)

        self.nucleus_detect_params = putils.ParamsApi(self.db_engine, NucleusDetectParams)
        self.nucleus_detect = putils.ProcessedApi(self.db_engine, NucleusDetect, NucleusDetectParams)

        self.nucleus_detect_viz = putils.SimpleApi(self.db_engine, NucleusDetectViz)

        self.nucleus_segment_params = putils.ParamsApi(self.db_engine, NucleusSegmentParams)
        self.nucleus_segment = putils.ProcessedApi(self.db_engine, NucleusSegment, NucleusSegmentParams)

        self.nucleus_segment_viz = putils.SimpleApi(self.db_engine, NucleusSegmentViz)

        self.cell_body_segment_params = putils.ParamsApi(self.db_engine, CellBodySegmentParams)
        self.cell_body_segment = putils.ProcessedApi(self.db_engine, CellBodySegment, CellBodySegmentParams)

        self.cell_body_segment_viz = putils.SimpleApi(self.db_engine, CellBodySegmentViz)

        self.analyze_params = putils.ParamsApi(self.db_engine, AnalyzeParams)
        self.analyze = putils.ProcessedApi(self.db_engine, Analyze, AnalyzeParams)

    def stitch_round_process(self, stitch_round_key, overwrite=False):
        with putils.session_scope(self.db_engine) as sess:
            stitch_round = sess.query(StitchRound).get(stitch_round_key)
            return process_stitch_round(stitch_round, overwrite=overwrite)

    def register_process(self, register_key, overwrite=False):
        with putils.session_scope(self.db_engine) as sess:
            register = sess.query(Register).get(register_key)
            return process_register(register, overwrite=overwrite)

    def register_to_analyze_process(self, analyze_key, overwrite=False):
        with putils.session_scope(self.db_engine) as sess:
            analyze = sess.query(Analyze).get(analyze_key)
            return process_register_to_analyze(analyze, overwrite=overwrite)

    def stitch_viz_round_process(self, stitch_viz_round_key, overwrite=False):
        # TODO: Get rid of params for this and use self._viz_process
        with putils.session_scope(self.db_engine) as sess:
            stitch_viz_round = sess.query(StitchVizRound).get(stitch_viz_round_key)
            data = storage.read_array(stitch_viz_round.stitch_round.path)
            params = stitch_viz_round.stitch_viz.params.as_dict()
            return storage.write_cloud_volume(data,
                                              stitch_viz_round.path,
                                              layer_type='image',
                                              overwrite=overwrite,
                                              **params)

    def _viz_process(self, table, key, layer_type, overwrite=False):
        with putils.session_scope(self.db_engine) as sess:
            viz = sess.query(table).get(key)
            data = storage.read_array(viz.parent.path)
            if layer_type == 'segmentation':
                # astype removes attributes!
                # https://github.com/pydata/xarray/pull/2070
                if data.dtype == np.int64:
                    attrs = data.attrs
                    data = data.astype(np.uint64)
                    data.attrs = attrs
                elif data.dtype == np.bool:
                    attrs = data.attrs
                    data = data.astype(np.uint8)
                    data.attrs = attrs
            return storage.write_cloud_volume(data, viz.path, layer_type=layer_type, overwrite=overwrite)

    def register_viz_process(self, key, overwrite=False):
        return self._viz_process(RegisterViz, key, layer_type='image', overwrite=overwrite)

    def nucleus_detect_viz_process(self, key, overwrite=False):
        return self._viz_process(NucleusDetectViz, key, layer_type='segmentation', overwrite=overwrite)

    def nucleus_segment_viz_process(self, key, overwrite=False):
        return self._viz_process(NucleusSegmentViz, key, layer_type='segmentation', overwrite=overwrite)

    def cell_body_segment_viz_process(self, key, overwrite=False):
        return self._viz_process(CellBodySegmentViz, key, layer_type='segmentation', overwrite=overwrite)

    # def register_create(self, stitch, **kwargs):
    #     register_params = RegisterParams.get_or_create(self.sess, **kwargs)
    #     a_rounds = [r.rnd for r in stitch.acquisition.rounds]
    #     s_rounds = [r.rnd for r in stitch.rounds]
    #     if a_rounds != s_rounds:
    #         raise ThickPipelineError('Cannot register until all rounds are stitched:\naquired:   %s\nstitched: %s' %
    #                                  (a_rounds, s_rounds))
    #     return Register.create(self.sess, stitch=stitch, params=register_params)

    def stitch_viz_link(self, stitch_viz_key, viewer_url=None, path_sub=None, nb_display=False):
        if viewer_url is None:
            viewer_url = os.environ['STARMAP_VIEWER']
        with putils.session_scope(self.db_engine) as sess:
            stitch_viz = sess.query(StitchViz).get(stitch_viz_key)
            acq_name = stitch_viz.stitch.acquisition.name
            paths = []
            for stitch_viz_round in stitch_viz.rounds:
                name = '%s-R%s-%s' % (acq_name, stitch_viz_round.rnd, stitch_viz.stitch.params.name)
                path = io.join(stitch_viz_round.path, str(stitch_viz_round.rnd))
                if path_sub:
                    for patt, repl in path_sub.items():
                        path = path.replace(patt, repl)
                paths.append((name, path))
            if nb_display:
                text = '%s-%s' % (acq_name, stitch_viz.stitch.params.name)
                viewer.nb_display_link(viewer_url, paths, text=text)
            else:
                viewer.get_url(viewer_url, paths)

    def register_viz_link(self, register_viz_key, viewer_url=None, path_sub=None, nb_display=False):
        if viewer_url is None:
            viewer_url = os.environ['STARMAP_VIEWER']
        with putils.session_scope(self.db_engine) as sess:
            register_viz = sess.query(RegisterViz).get(register_viz_key)
            register = register_viz.parent
            stitch = register.stitch
            acquisition = stitch.acquisition
            paths = []
            for rnd in range(len(acquisition.rounds)):
                name = '%s-R%s-%s-%s' % (acquisition.name, rnd, stitch.params.name, register.params.name)
                path = io.join(register_viz.path, str(rnd))
                if path_sub:
                    for patt, repl in path_sub.items():
                        path = path.replace(patt, repl)
                paths.append((name, path))
            if nb_display:
                text = '%s-%s-%s' % (acquisition.name, stitch.params.name, register.params.name)
                viewer.nb_display_link(viewer_url, paths, text=text)
            else:
                return viewer.get_url(viewer_url, paths)

    def segment_viz_link(self, cell_body_segment_viz_key, viewer_url=None, path_sub=None, nb_display=False):
        if viewer_url is None:
            viewer_url = os.environ['STARMAP_VIEWER']
        with putils.session_scope(self.db_engine) as sess:
            cell_body_segment_viz = sess.query(CellBodySegmentViz).get(cell_body_segment_viz_key)
            cell_body_segment = cell_body_segment_viz.parent
            nucleus_segment = cell_body_segment.nucleus_segment
            nucleus_detect = nucleus_segment.nucleus_detect
            register = nucleus_detect.register
            stitch = register.stitch
            acquisition = stitch.acquisition

            name = '-'.join([acquisition.name, stitch.params.name, register.params.name])

            paths = []
            for element in [nucleus_detect, nucleus_segment, cell_body_segment]:
                name = '-'.join([name, element.params.name])
                # TODO: Have viz creator store round, channel, stain metadata and use here
                path = io.join(element.viz.path, '0')
                if path_sub:
                    for patt, repl in path_sub.items():
                        path = path.replace(patt, repl)
                paths.append((name, path))

            if nb_display:
                viewer.nb_display_link(viewer_url, paths, text=name)
            else:
                viewer.get_url(viewer_url, paths)


def process_stitch_round(stitch_round, overwrite=False):
    acq_round = stitch_round.acquisition_round
    rnd_prefix = acq_round.prefix
    encoding = [aqc_chn.encoding for aqc_chn in acq_round.channels]

    rnd = stitch_round.rnd
    processed_dir = stitch_round.path
    params = stitch_round.stitch.params.as_dict()

    return stitch_lib.stitch_round(rnd_prefix, rnd, encoding, processed_dir, overwrite=overwrite, **params)


# def process_analyze(analyze, overwrite=False):
#     cell_body_segment = analyze.cell_body_segment
#     nucleus_segment = cell_body_segment.nucleus_segment
#     nucleus_detect = nucleus_segment.nucleus_detect
#     register = nucleus_detect.register

#     data_reg = storage.read_array(register.path)
#     data_nuc_seg = storage.read_array(nucleus_segment.path)
#     data_cell_body_seg = storage.read_array(cell_body_segment.path)

#     dfs_analysis = analysis.analyze(data_reg, data_nuc_seg, data_cell_body_seg, **analyze.params.as_dict())
#     tasks = storage.write_df_all(dfs_analysis, analyze.path, overwrite=overwrite)

#     return dfs_analysis, tasks


def process_register(register, overwrite=False):
    stitch = register.stitch
    paths = [stitch_round.path for stitch_round in stitch.rounds]
    data_stitch = storage.read_stitch(paths)
    data_reg, _, _ = registration_lib.register(data_stitch, **register.params.as_dict())
    tasks = storage.write_array(data_reg, register.path, overwrite=overwrite)
    return data_reg, tasks


def process_register_to_analyze(analyze, overwrite=False):
    cell_body_segment = analyze.cell_body_segment
    nucleus_segment = cell_body_segment.nucleus_segment
    nucleus_detect = nucleus_segment.nucleus_detect
    register = nucleus_detect.register

    tasks = []

    data_reg, tasks_reg = process_register(register, overwrite)
    tasks.append(tasks_reg)

    # Cannot slice directly on non-indexed dimension `encoding`, so use where clause instead.
    # https://github.com/pydata/xarray/issues/2028
    # data_dapi = data_reg.sel(round=round_base, encoding=stain_base)
    # TODO: Move dapi extraction and backround subtraction to another stage.
    round_select = (data_reg.coords['round'] == nucleus_detect.params.round_base)
    channel_select = (data_reg.coords['encoding'] == nucleus_detect.params.stain_base)
    data_detect_base = data_reg.where(round_select & channel_select, drop=True)
    try:
        # Should select only one volume (i.e. round/channel combination)
        data_detect_base = data_detect_base.reset_index('volume').squeeze('volume')
    except IndexError:
        raise ThickPipelineError(
            'Round/channel used for detection are not present or are not unique. Round=%s, Encoding=%s' %
            (nucleus_detect.params.round_base, nucleus_detect.params.stain_base))

    # Delete parameters used for data_dapi determination.
    npars = nucleus_detect.params.as_dict()
    del npars['round_base']
    del npars['stain_base']
    data_nuc_detect = detection.detect(data_detect_base, **npars)
    tasks.append(storage.write_array(data_nuc_detect, nucleus_detect.path, overwrite=overwrite))

    data_nuc_seg = segmentation.segment(data_detect_base, data_nuc_detect, **nucleus_segment.params.as_dict())
    tasks.append(storage.write_array(data_nuc_seg, nucleus_segment.path, overwrite=overwrite))

    data_cell_body_seg = segmentation.constant_dilation(data_nuc_seg, **cell_body_segment.params.as_dict())
    tasks.append(storage.write_array(data_cell_body_seg, cell_body_segment.path, overwrite=overwrite))

    dfs_analysis = analysis.analyze(data_reg, data_nuc_seg, data_cell_body_seg, **analyze.params.as_dict())
    tasks.append(storage.write_df_all(dfs_analysis, analyze.path, overwrite=overwrite))

    return dfs_analysis, tasks


# def nucleus_detect_run(nucleus_detect, overwrite=True):
#     # Read the original DAPI data from the corresponding registered data.
#     round_detect = 0
#     channel_map = nucleus_detect.register.stitch.acquisition.channel_map('stain', 'DAPI')
#     channel_dapi = channel_map[round_detect]
#     data_register = storage.read(nucleus_detect.register.path)
#     data_dapi = data_register['registered'][round_detect].sel(channel=channel_dapi).squeeze(dim='round')

#     params = nucleus_detect.params
#     data_detect = detection.detect(data_dapi, params.filter_size, params.gaussian_sigma, params.clip_sigma,
#                                    params.hysteresis_sigma, params.fill_volume, params.depth)

#     return storage.write({'detected': data_detect}, nucleus_detect.path, overwrite=overwrite)

# def nucleus_segment_run(nucleus_segment, overwrite=True):
#     # Read the original DAPI data from the corresponding registered data.
#     round_detect = 0
#     channel_map = nucleus_segment.nucleus_detect.register.stitch.acquisition.channel_map('stain', 'DAPI')
#     channel_dapi = channel_map[round_detect]
#     data_register = storage.read(nucleus_segment.nucleus_detect.register.path)
#     data_dapi = data_register['registered'][round_detect].sel(channel=channel_dapi).squeeze(dim='round')

#     # Read the nucleus detection mask
#     data_detect = storage.read(nucleus_segment.detect.path)['detected']

#     params = nucleus_segment.params
#     data_segment = segmentation.segment(data_dapi, data_detect, params.maxima_method, params.maxima_footprint,
#                                         params.watershed_connectivity)

#     return storage.write({'segmented': data_segment}, nucleus_segment.path, overwrite=overwrite)

# def cell_body_segment_run(cell_body_segment, overwrite=True):
#     data_nucleus_segment = storage.read(cell_body_segment.nucleus.path)['segmented']
#     params = cell_body_segment.params
#     data_cell_body_segment = segmentation.constant_dilation(data_nucleus_segment, params.footprint, params.iterations)
#     return storage.write({'segmented': data_cell_body_segment}, cell_body_segment.path, overwrite=overwrite)
