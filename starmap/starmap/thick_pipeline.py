"""Processing library for thick section pipeline."""
import os

from starmap import (analysis, detection, io, pipeline_utils, registration_lib, segmentation_cellpose,
                     segmentation_dilation, segmentation_heurestic, stitch_lib, storage, thick_models, viewer)


class ThickPipelineError(Exception):
    pass


class ThickPipeline:
    def __init__(self, models=None):
        if models is None:
            _, models = thick_models.get_schema_from_env()
        self.models = models

    def add_acquisition(self, name, path, schema):
        return pipeline_utils.add_acquisition(self.models, name, path, schema)

    def process_stitch_round(self, key, overwrite=False):
        if not overwrite:
            self.models.StitchRound().make(key)
        acq_path = (self.models.Acquisition & key).fetch1('acquisition_path')
        prefix_query = self.models.AcquisitionRoundPrefix & key
        prefix = prefix_query.fetch1('acquisition_round_prefix')
        full_prefix = io.join(acq_path, prefix)
        encoding_query = self.models.Acquisition.AcquisitionChannel & key
        encoding = encoding_query.fetch('acquisition_channel_encoding', order_by='acquisition_channel')
        path = (self.models.StitchRound & key).fetch1('stitch_round_path')
        params = (self.models.StitchParams & key).fetch1()
        del params['stitch_params_name']
        rnd = key['acquisition_round']
        return stitch_lib.stitch_round(full_prefix, rnd, encoding, path, overwrite=overwrite, **params)

    def process_stitch_round_viz(self, key, overwrite=False):
        if not overwrite:
            self.models.StitchRoundViz().populate(key)
        in_path = (self.models.StitchRound & key).fetch1('stitch_round_path')
        out_path = (self.models.StitchRoundViz & key).fetch1('stitch_round_viz_path')
        data = storage.read_array(in_path)
        return storage.write_cloud_volume(data, out_path, layer_type='image', overwrite=overwrite)

    def process_register(self, key, overwrite=False):
        if not overwrite:
            self.models.Register().populate(key)
        stitch_paths = (self.models.StitchRound & key).fetch('stitch_round_path', order_by='acquisition_round')
        reg_path, viz_path = (self.models.Register & key).fetch1('register_path', 'register_viz_path')
        params = (self.models.RegisterParams & key).fetch1()
        del params['register_params_name']

        data_stitch = storage.read_stitch(stitch_paths)
        data_stitch = data_stitch.chunk({'z': -1})
        data_reg, shift_orig, shift_smooth = registration_lib.register(data_stitch, **params)

        tasks = storage.write_array_all([data_reg, shift_orig, shift_smooth], reg_path, overwrite=overwrite)
        viz_task = storage.write_cloud_volume(data_reg, viz_path, layer_type='image', overwrite=overwrite)
        tasks.append(viz_task)
        return data_reg, tasks

    def process_detect_volume(self, key, overwrite=False):
        if not overwrite:
            self.models.DetectVolume().populate(key)
        reg_path = (self.models.Register & key).fetch1('register_path')
        detect_path, viz_path = (self.models.DetectVolume & key).fetch1('detect_volume_path', 'detect_volume_viz_path')
        params = (self.models.DetectVolumeParams & key).fetch1()
        del params['detect_volume_params_name']

        data_reg = storage.read_array(reg_path)
        data_detect = detection.detect_volume_slice(data_reg, **params)
        tasks = [
            storage.write_array(data_detect, detect_path, overwrite=overwrite),
            storage.write_cloud_volume(data_detect, viz_path, layer_type='image', overwrite=overwrite),
        ]
        return data_detect, tasks

    def process_nucleus_detect(self, key, overwrite=False):
        if not overwrite:
            self.models.NucleusDetect().populate(key)
        detect_path = (self.models.DetectVolume & key).fetch1('detect_volume_path')
        nuc_path, viz_path = (self.models.NucleusDetect & key).fetch1('nucleus_detect_path', 'nucleus_detect_viz_path')
        params = (self.models.NucleusDetectParams & key).fetch1()
        del params['nucleus_detect_params_name']
        detect_volume = storage.read_array(detect_path)
        data = detection.detect(detect_volume, **params)

        tasks = [
            storage.write_array(data, nuc_path, overwrite=overwrite),
            storage.write_cloud_volume(data, viz_path, layer_type='segmentation', overwrite=overwrite),
        ]

        return data, tasks

    def process_nucleus_segment(self, key, overwrite=False):
        if not overwrite:
            self.models.NucleusSegment().populate(key)
        detect_path = (self.models.DetectVolume & key).fetch1('detect_volume_path')
        nuc_path, viz_path = (self.models.NucleusSegment & key).fetch1('nucleus_segment_path',
                                                                       'nucleus_segment_viz_path')
        params = (self.models.NucleusSegmentParams & key).fetch1()

        algorithm = params['nucleus_segment_algorithm']
        del params['nucleus_segment_params_name']
        del params['nucleus_segment_algorithm']

        data_detect = storage.read_array(detect_path)
        if algorithm == 'cellpose':
            data = segmentation_cellpose.segment_cellpose(data_detect, **params)
        else:
            nucleus_mask_path = (self.models.NucleusDetect & key).fetch1('nucleus_detect_path')
            data_mask = storage.read_array(nucleus_mask_path)
            data = segmentation_heurestic.segment_heurestic(data_detect, data_mask, **params)

        tasks = [
            storage.write_array(data, nuc_path, overwrite=overwrite),
            storage.write_cloud_volume(data, viz_path, layer_type='segmentation', overwrite=overwrite),
        ]
        return data, tasks

    def process_cell_body_segment(self, key, overwrite=False):
        if not overwrite:
            self.models.CellBodySegment().populate(key)

        nucleus_segment_path = (self.models.NucleusSegment & key).fetch1('nucleus_segment_path')
        cb_path, viz_path = (self.models.CellBodySegment & key).fetch1('cell_body_segment_path',
                                                                       'cell_body_segment_viz_path')
        params = (self.models.CellBodySegmentParams & key).fetch1()
        del params['cell_body_segment_params_name']

        data_nuc_seg = storage.read_array(nucleus_segment_path)
        # TODO: Make this a parameter
        data_nuc_seg = data_nuc_seg.chunk({'z': -1, 'y': 512, 'x': 512})
        data = segmentation_dilation.segment_dilation(data_nuc_seg, **params)

        tasks = [
            storage.write_array(data, cb_path, overwrite=overwrite),
            storage.write_cloud_volume(data, viz_path, layer_type='segmentation', overwrite=overwrite),
        ]
        return data, tasks

    def process_analyze(self, key, overwrite=False):
        if not overwrite:
            self.models.Analyze().populate(key)
        reg_path = (self.models.Register & key).fetch1('register_path')
        nuc_seg_path = (self.models.NucleusSegment & key).fetch1('nucleus_segment_path')
        cb_seg_path = (self.models.CellBodySegment & key).fetch1('cell_body_segment_path')
        path = (self.models.Analyze & key).fetch1('analyze_path')
        params = (self.models.AnalyzeParams & key).fetch1()
        del params['analyze_params_name']

        data_reg = storage.read_array(reg_path)
        data_nuc_seg = storage.read_array(nuc_seg_path)
        data_cb_seg = storage.read_array(cb_seg_path)

        dfs_analysis = analysis.analyze(data_reg, data_nuc_seg, data_cb_seg, **params)
        tasks = storage.write_df_all(dfs_analysis, path, overwrite=overwrite)
        return dfs_analysis, tasks

    def stitch_viz_link(self, key, viewer_url=None, path_sub=None, nb_display=False):
        if viewer_url is None:
            viewer_url = os.environ['STARMAP_VIEWER']

        paths = []
        for key_rnd in (self.models.StitchRound & key).fetch(as_dict=True, order_by='acquisition_round'):
            name = '%(acquisition_name)s-R%(acquisition_round)s-%(stitch_params_name)s' % key_rnd
            path = io.join(key_rnd['stitch_round_viz_path'], str(key_rnd['acquisition_round']))
            if path_sub:
                for patt, repl in path_sub.items():
                    path = path.replace(patt, repl)
            paths.append((name, path))
        if nb_display:
            text = '%(acquisition_name)s-%(stitch_params_name)s' % key
            return viewer.nb_display_link(viewer_url, paths, text=text)
        else:
            viewer.get_url(viewer_url, paths)

    def register_viz_link(self, key, viewer_url=None, path_sub=None, nb_display=False):
        if viewer_url is None:
            viewer_url = os.environ['STARMAP_VIEWER']
        text, paths = self.register_viz_paths(key, path_sub)
        if nb_display:
            viewer.nb_display_link(viewer_url, paths, text=text)
        else:
            return viewer.get_url(viewer_url, paths)

    def register_viz_paths(self, key, path_sub):
        register = (self.models.Register & key).fetch1()
        text = '%(acquisition_name)s-%(stitch_params_name)s-%(register_params_name)s' % key
        paths = []
        rounds = (self.models.StitchRound & key).fetch('acquisition_round', order_by='acquisition_round')
        for rnd in rounds:
            path = io.join(register['register_viz_path'], str(rnd))
            key_rnd = {**register, 'round': rnd}
            name = '%(acquisition_name)s-R%(round)s-%(stitch_params_name)s-%(register_params_name)s' % key_rnd
            if path_sub:
                for patt, repl in path_sub.items():
                    path = path.replace(patt, repl)
            paths.append((name, path))
        return text, paths

    def segment_viz_link(self, key, viewer_url=None, path_sub=None, nb_display=False):
        if viewer_url is None:
            viewer_url = os.environ['STARMAP_VIEWER']
        name, paths = self.segment_viz_paths(key, path_sub)
        if nb_display:
            viewer.nb_display_link(viewer_url, paths, text=name)
        else:
            return viewer.get_url(viewer_url, paths)

    def segment_viz_paths(self, key, path_sub=None):
        rnd_base = (self.models.DetectVolumeParams & key).fetch1('round_base')

        name = '-'.join(key[s] for s in ['acquisition_name', 'stitch_params_name', 'register_params_name'])
        paths = []

        info = [
            (self.models.DetectVolume, 'detect_volume'),
            (self.models.NucleusSegment, 'nucleus_segment'),
            (self.models.CellBodySegment, 'cell_body_segment'),
        ]

        for tbl, stub in info:
            name += '-' + key[stub + '_params_name']
            path_base = (tbl & key).fetch1(stub + '_viz_path')
            path = f'{path_base}/{rnd_base}'
            if path_sub:
                for patt, repl in path_sub.items():
                    path = path.replace(patt, repl)
            paths.append((name, path))

        return name, paths
