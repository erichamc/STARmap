"""Metadata interface for thin section pipeline."""
import json

from starmap2 import analysis
from starmap2 import barcode
from starmap2 import detection
from starmap2 import io
from starmap2 import raw_data
from starmap2 import registration_lib
from starmap2 import segmentation
from starmap2 import stitch_lib
from starmap2 import storage
from starmap2 import viewer

from starmap2 import pipeline_utils
from starmap2.thick_models import *  # pylint: disable=wildcard-import, unused-wildcard-import


class ThickPipelineError(Exception):
    pass


def recreate_db(db_name, instance_url=None):
    return pipeline_utils.recreate_db(Metadata, db_name, instance_url)


class ThickMetadata(pipeline_utils.CommonMetadata):
    def acquisition_get(self, name):
        return self.sess.query(Acquisition).filter_by(name=name).one()

    def acquisition_list(self):
        acq_list = self.sess.query(Acquisition).all()
        return [pipeline_utils.to_dict(acq, skip_fields=['barcode_map']) for acq in acq_list]

    def acquisition_create(self, name, dirname):
        raw_data_path = raw_data.RawDataPath(dirname, round_names=None)
        fname_schema = raw_data_path.fname_schema()
        raw_schema = json.load(io.fopen(fname_schema, 'r'))
        schema = barcode.normalize_schema(raw_schema)

        acq = Acquisition(name=name, path=dirname, barcode_map=schema.get('barcode_map'))

        for rnd, round_info in enumerate(schema['rounds']):
            acq_round = AcquisitionRound(rnd=rnd, type_=round_info['type'])

            for channel, channel_info in enumerate(round_info['channels']):
                acq_channel = AcquisitionChannel(channel=channel,
                                                 type_=channel_info['type'],
                                                 wavelength_nm=channel_info.get('wavelength_nm'),
                                                 encoding=channel_info.get('encoding'))
                acq_round.channels.append(acq_channel)
            acq.rounds.append(acq_round)
        self.sess.add(acq)
        self.sess.commit()
        return acq

    def acquisition_round_add_prefix(self, acquisition, rnd, prefix):
        acq_round = acquisition.get_round(rnd)
        assert acq_round.prefix is None, 'Cannot overwrite existing prefix'
        acq_round.prefix = io.join(acquisition.path, prefix)
        self.sess.add(acq_round)
        self.sess.commit()
        return acq_round

    def stitch_get_by_id(self, id_):
        return Stitch.get_by_id(self.sess, id_)

    def stitch_get(self, acq, params):
        stitch_params = StitchParams.get(self.sess, **params)
        query = self.sess.query(Stitch).filter_by(acquisition=acq, params=stitch_params)
        return query.one()

    def stitch_get_or_create(self, acquisition, **kwargs):
        stitch_params = StitchParams.get_or_create(self.sess, **kwargs)
        stitch = self.sess.query(Stitch).filter_by(acquisition=acquisition, params=stitch_params).one_or_none()
        if stitch:
            return stitch
        return Stitch.create(self.sess, acquisition=acquisition, params=stitch_params)

    def stitch_create(self, acquisition, **kwargs):
        stitch_params = StitchParams.get_or_create(self.sess, **kwargs)
        return Stitch.create(self.sess, acquisition=acquisition, params=stitch_params)

    def stitch_round_get_or_create(self, stitch, rnd):
        for stitch_round in stitch.rounds:
            if stitch_round.rnd == rnd:
                return stitch_round
        return self.stitch_round_create(stitch, rnd)

    def stitch_round_create(self, stitch, rnd):
        for acq_round in stitch.acquisition.rounds:
            if acq_round.rnd == rnd:
                return StitchRound.create(self.sess, stitch=stitch, acquisition_round=acq_round, rnd=rnd)
        raise ThickPipelineError('Cannot create stitch_round until acquisition_round has been created')

    def stitch_viz_get_or_create(self, stitch, **kwargs):
        stitch_viz_params = StitchVizParams.get_or_create(self.sess, **kwargs)
        stitch_viz = self.sess.query(StitchViz).filter_by(stitch=stitch, params=stitch_viz_params).one_or_none()
        if stitch_viz:
            return stitch_viz
        return StitchViz.create(self.sess, stitch=stitch, params=stitch_viz_params)

    def stitch_viz_create(self, stitch, **kwargs):
        viz_params = StitchVizParams.get_or_create(self.sess, **kwargs)
        return StitchViz.create(self.sess, stitch=stitch, params=viz_params)

    def stitch_round_viz_get_or_create(self, stitch_viz, rnd):
        for stitch_viz_round in stitch_viz.rounds:
            if stitch_viz_round.rnd == rnd:
                return stitch_viz_round
        return self.stitch_round_viz_create(stitch_viz, rnd)

    def stitch_round_viz_create(self, stitch_viz, rnd):
        for stitch_round in stitch_viz.stitch.rounds:
            if stitch_round.rnd == rnd:
                return StitchRoundViz.create(self.sess, stitch_viz=stitch_viz, stitch_round=stitch_round, rnd=rnd)
        raise ThickPipelineError('Cannot create stitch_round_viz until stitch_round has been created')

    def register_get_or_create(self, stitch, **kwargs):
        register_params = RegisterParams.get_or_create(self.sess, **kwargs)
        register = self.sess.query(Register).filter_by(stitch=stitch, params=register_params).one_or_none()
        if register:
            return register
        a_rounds = [r.rnd for r in stitch.acquisition.rounds]
        s_rounds = [r.rnd for r in stitch.rounds]
        if a_rounds != s_rounds:
            raise ThickPipelineError('Cannot register until all rounds are stitched:\naquired:   %s\nstitched: %s' %
                                     (a_rounds, s_rounds))
        return Register.create(self.sess, stitch=stitch, params=register_params)

    def nucleus_detect_get_or_create(self, register, **kwargs):
        detect_params = NucleusDetectParams.get_or_create(self.sess, **kwargs)
        detect = self.sess.query(NucleusDetect).filter_by(register=register, params=detect_params).one_or_none()
        if detect:
            return detect
        return NucleusDetect.create(self.sess, register=register, params=detect_params)

    def nucleus_segment_get_or_create(self, nucleus_detect, **kwargs):
        segment_params = NucleusSegmentParams.get_or_create(self.sess, **kwargs)
        segment = self.sess.query(NucleusSegment).filter_by(nucleus_detect=nucleus_detect,
                                                            params=segment_params).one_or_none()
        if segment:
            return segment
        return NucleusSegment.create(self.sess, nucleus_detect=nucleus_detect, params=segment_params)

    def cell_body_segment_get_or_create(self, nucleus_segment, **kwargs):
        segment_params = CellBodySegmentParams.get_or_create(self.sess, **kwargs)
        segment = self.sess.query(CellBodySegment).filter_by(nucleus_segment=nucleus_segment,
                                                             params=segment_params).one_or_none()
        if segment:
            return segment
        return CellBodySegment.create(self.sess, nucleus_segment=nucleus_segment, params=segment_params)

    def analyze_get_or_create(self, cell_body_segment, **kwargs):
        analyze_params = AnalyzeParams.get_or_create(self.sess, **kwargs)
        analyze = self.sess.query(Analyze).filter_by(cell_body_segment=cell_body_segment,
                                                     params=analyze_params).one_or_none()
        if analyze:
            return analyze
        return Analyze.create(self.sess, cell_body_segment=cell_body_segment, params=analyze_params)

    def fov_viz_links(self, acq_name, viewer_url, path_sub=None):
        query = self.sess.query(StitchParams, Stitch)
        query = query.join(Stitch).join(Acquisition)
        query = query.filter(Acquisition.name == acq_name)
        query = query.filter(StitchParams.fov.isnot(None))
        query = query.order_by(StitchParams.fov)
        for stitch_params, stitch in query.all():
            for stitch_viz in stitch.vizes:
                paths = []
                for stitch_round_viz in stitch_viz.rounds:
                    name = '%s-fov%s-rnd%s-dwnsmp%s' % (acq_name, stitch_params.fov, stitch_round_viz.rnd,
                                                        stitch_viz.params.downsamples)
                    path = io.join(stitch_round_viz.path, str(stitch_round_viz.rnd))
                    for patt, repl in path_sub.items():
                        path = path.replace(patt, repl)
                    paths.append((name, path))
                viewer.nb_display_link(viewer_url, paths, text=name)


def process_stitch_round(stitch_round, overwrite=False):
    acq_round = stitch_round.acquisition_round
    rnd_prefix = acq_round.prefix
    encoding = [aqc_chn.encoding for aqc_chn in acq_round.channels]

    rnd = stitch_round.rnd
    processed_dir = stitch_round.path
    params = stitch_round.stitch.params.as_dict()

    return stitch_lib.stitch_round(rnd_prefix, rnd, encoding, processed_dir, overwrite=overwrite, **params)


def process_stitch_round_viz(stitch_round_viz, overwrite=False):
    data = storage.read_array(stitch_round_viz.stitch_round.path)
    params = stitch_round_viz.stitch_viz.params
    return storage.write_cloud_volume(data, stitch_round_viz.path, overwrite=overwrite, **params.as_dict())


def process_analyze(analyze, overwrite=False):
    cell_body_segment = analyze.cell_body_segment
    nucleus_segment = cell_body_segment.nucleus_segment
    nucleus_detect = nucleus_segment.nucleus_detect
    register = nucleus_detect.register

    data_reg = storage.read_array(register.path)
    data_nuc_seg = storage.read_array(nucleus_segment.path)
    data_cell_body_seg = storage.read_array(cell_body_segment.path)

    dfs_analysis = analysis.analyze(data_reg, data_nuc_seg, data_cell_body_seg, **analyze.params.as_dict())
    tasks = storage.write_df_all(dfs_analysis, analyze.path, overwrite=overwrite)

    return dfs_analysis, tasks


def process_stitch_to_analyze(analyze, overwrite=False):
    cell_body_segment = analyze.cell_body_segment
    nucleus_segment = cell_body_segment.nucleus_segment
    nucleus_detect = nucleus_segment.nucleus_detect
    register = nucleus_detect.register
    stitch = register.stitch

    paths = [stitch_round.path for stitch_round in stitch.rounds]
    data_stitch = storage.read_stitch(paths)

    tasks = []

    data_reg, _, _ = registration_lib.register(data_stitch, **register.params.as_dict())
    tasks.append(storage.write_array(data_reg, register.path, overwrite=overwrite))

    # Cannot slice directly on non-indexed dimension `encoding`, so use where clause instead.
    # https://github.com/pydata/xarray/issues/2028
    # data_dapi = data_reg.sel(round=round_base, encoding=stain_base)
    # TODO: Move dapi extraction and backround subtraction to another stage.
    data_dapi = data_reg.sel(round=nucleus_detect.params.round_base)
    data_dapi = data_dapi.where(data_dapi.coords['encoding'] == nucleus_detect.params.stain_base, drop=True)
    data_dapi = data_dapi.squeeze('channel')

    # Delete parameters used for data_dapi determination.
    npars = nucleus_detect.params.as_dict()
    del npars['round_base']
    del npars['stain_base']
    data_nuc_detect = detection.detect(data_dapi, **npars)
    tasks.append(storage.write_array(data_nuc_detect, nucleus_detect.path, overwrite=overwrite))

    data_nuc_seg = segmentation.segment(data_dapi, data_nuc_detect, **nucleus_segment.params.as_dict())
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
