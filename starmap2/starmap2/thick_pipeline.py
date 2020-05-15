"""Metadata interface for thin section pipeline."""
import json

from starmap2 import barcode
from starmap2 import detection
from starmap2 import io
from starmap2 import raw_data
from starmap2 import registration_lib
from starmap2 import segmentation
from starmap2 import stitch_lib
from starmap2 import storage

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

    def stitch_get(self, acq, params):
        stitch_params = StitchParams.get(self.sess, **params)
        query = self.sess.query(Stitch).filter_by(acquisition_id=acq.id_, params_id=stitch_params.id_)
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

    def nuclei_detect_get_or_create(self, register, **kwargs):
        detect_params = NucleiDetectParams.get_or_create(self.sess, **kwargs)
        detect = self.sess.query(NucleiDetect).filter_by(register=register, params=detect_params).one_or_none()
        if detect:
            return detect
        return NucleiDetect.create(self.sess, register=register, params=detect_params)

    def nuclei_segment_get_or_create(self, nuclei_detect, **kwargs):
        segment_params = NucleiSegmentParams.get_or_create(self.sess, **kwargs)
        segment = self.sess.query(NucleiSegment).filter_by(nuclei_detect=nuclei_detect,
                                                           params=segment_params).one_or_none()
        if segment:
            return segment
        return NucleiSegment.create(self.sess, nuclei_detect=nuclei_detect, params=segment_params)

    def cell_body_segment_get_or_create(self, nuclei_segment, **kwargs):
        segment_params = CellBodySegmentParams.get_or_create(self.sess, **kwargs)
        segment = self.sess.query(CellBodySegment).filter_by(nuclei_segment=nuclei_segment,
                                                             params=segment_params).one_or_none()
        if segment:
            return segment
        return CellBodySegment.create(self.sess, nuclei_segment=nuclei_segment, params=segment_params)


def stitch_round_run(stitch_round, overwrite=False):
    rnd_prefix = stitch_round.acquisition_round.prefix
    rnd = stitch_round.rnd
    processed_dir = stitch_round.path
    params = stitch_round.stitch.params.params
    return stitch_lib.stitch_round(rnd_prefix, rnd, processed_dir, overwrite=overwrite, **params)


def register_run(register, overwrite=False):
    stitch_paths = {}
    for rnd, stitch_round in enumerate(register.stitch.rounds):
        stitch_paths[rnd] = [stitch_round.path]

    data_stitch = storage.read_stitch(stitch_paths)

    channels = register.stitch.acquisition.channel_map('stain', 'DAPI', require_all=True)

    round_base = register.params.round_base
    upsample_factor = register.params.upsample_factor
    depth_xy = register.params.depth_xy

    base = data_stitch[round_base].sel(channel=channels[round_base]).squeeze('round')

    result = {}
    for rnd, data in data_stitch.items():
        if rnd == round_base:
            result[rnd] = {'registered': data}
        else:
            result[rnd] = registration_lib.register(base, data, channels, depth_xy, upsample_factor=upsample_factor)
    return storage.write(result, register.path, overwrite=overwrite)


def nuclei_detect_run(nuclei_detect, overwrite=True):
    # Read the original DAPI data from the corresponding registered data.
    round_detect = 0
    channel_map = nuclei_detect.register.stitch.acquisition.channel_map('stain', 'DAPI')
    channel_dapi = channel_map[round_detect]
    data_register = storage.read(nuclei_detect.register.path)
    data_dapi = data_register['registered'][round_detect].sel(channel=channel_dapi).squeeze(dim='round')

    params = nuclei_detect.params
    data_detect = detection.detect(data_dapi, params.filter_size, params.gaussian_sigma, params.clip_sigma,
                                   params.hysteresis_sigma, params.fill_volume, params.depth)

    return storage.write({'detected': data_detect}, nuclei_detect.path, overwrite=overwrite)


def nuclei_segment_run(nuclei_segment, overwrite=True):
    # Read the original DAPI data from the corresponding registered data.
    round_detect = 0
    channel_map = nuclei_segment.nuclei_detect.register.stitch.acquisition.channel_map('stain', 'DAPI')
    channel_dapi = channel_map[round_detect]
    data_register = storage.read(nuclei_segment.nuclei_detect.register.path)
    data_dapi = data_register['registered'][round_detect].sel(channel=channel_dapi).squeeze(dim='round')

    # Read the nuclei detection mask
    data_detect = storage.read(nuclei_segment.detect.path)['detected']

    params = nuclei_segment.params
    data_segment = segmentation.segment(data_dapi, data_detect, params.maxima_method, params.maxima_footprint,
                                        params.watershed_connectivity)

    return storage.write({'segmented': data_segment}, nuclei_segment.path, overwrite=overwrite)


def cell_body_segment_run(cell_body_segment, overwrite=True):
    data_nuclei_segment = storage.read(cell_body_segment.nuclei.path)['segmented']
    params = cell_body_segment.params
    data_cell_body_segment = segmentation.constant_dilation(data_nuclei_segment, params.footprint, params.iterations)
    return storage.write({'segmented': data_cell_body_segment}, cell_body_segment.path, overwrite=overwrite)
