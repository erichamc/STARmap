"""Processing library for thick section pipeline."""
import os

from starmap2 import analysis, detection, io, registration_lib, segmentation, stitch_lib, storage, thick_models, viewer


class ThickPipelineError(Exception):
    pass


class ThickPipeline:
    def __init__(self, models=None):
        if models is None:
            _, models = thick_models.get_schema_from_env()
        self.models = models

    def process_stitch_round(self, key, overwrite=False):
        rnd = key['stitch_round']
        acq_path = (self.models.Acquisition & key).fetch1('acquisition_path')
        prefix_query = self.models.AcquisitionRoundPrefix & key & {'acquisition_round': rnd}
        prefix = prefix_query.fetch1('acquisition_round_prefix')
        full_prefix = io.join(acq_path, prefix)
        encoding_query = self.models.Acquisition.AcquisitionChannel & key & {'acquisition_round': rnd}
        encoding = encoding_query.fetch('acquisition_channel_encoding', order_by='acquisition_channel')
        path = (self.models.StitchRound & key).fetch1('stitch_round_path')
        params = (self.models.StitchParams & key).fetch1()
        del params['stitch_params_name']
        return stitch_lib.stitch_round(full_prefix, rnd, encoding, path, overwrite=overwrite, **params)

    def process_stitch_round_viz(self, key, overwrite=False):
        in_path = (self.models.StitchRound & key).fetch1('stitch_round_path')
        out_path = (self.models.StitchRoundViz & key).fetch1('stitch_round_viz_path')
        data = storage.read_array(in_path)
        return storage.write_cloud_volume(data, out_path, layer_type='image', overwrite=overwrite)

    def process_register(self, key, overwrite=True):
        stitch_paths = (self.models.StitchRound & key).fetch('stitch_round_path', order_by='stitch_round')
        path = (self.models.Register & key).fetch1('register_path')
        params = (self.models.RegisterParams & key).fetch1()
        del params['register_params_name']
        data_stitch = storage.read_stitch(stitch_paths)
        data_stitch = data_stitch.chunk({'z': -1})
        data_reg, shift_orig, shift_smooth = registration_lib.register(data_stitch, **params)
        tasks = storage.write_array_all([data_reg, shift_orig, shift_smooth], path, overwrite=overwrite)
        return data_reg, tasks

    def process_register_viz(self, key, overwrite=False):
        in_path = (self.models.Register & key).fetch1('register_path')
        out_path = (self.models.RegisterViz & key).fetch1('register_viz_path')
        data = storage.read_array(in_path)
        return storage.write_cloud_volume(data, out_path, layer_type='image', overwrite=overwrite)

    def process_detect_volume(self, key, overwrite=False):
        reg_path = (self.models.Register & key).fetch1('register_path')
        path = (self.models.DetectVolume & key).fetch1('detect_volume_path')
        params = (self.models.DetectVolumeParams & key).fetch1()
        del params['detect_volume_params_name']

        data_reg = storage.read_array(reg_path)
        data_reg = data_reg.chunk({'y': 512, 'x': 512})

        print('Selecting data for detection.  If you do not see "done selecting" soon, make sure to start a client')
        round_select = (data_reg.coords['round'] == params['round_base'])
        channel_select = (data_reg.coords['encoding'] == params['stain_base'])
        data_detect_base = data_reg.where(round_select & channel_select, drop=True)
        try:
            # Should select only one volume (i.e. round/channel combination)
            data_detect_base = data_detect_base.reset_index('volume').squeeze('volume')
        except IndexError:
            raise ThickPipelineError('Detection volume is not present or not unique.  Params: %s' % str(params))
        print('... done selecting')

        return data_detect_base, storage.write_array(data_detect_base, path, overwrite=overwrite)

    def process_detect_volume_viz(self, key, overwrite=False):
        in_path = (self.models.DetectVolume & key).fetch1('detect_volume_path')
        out_path = (self.models.DetectVolumeViz & key).fetch1('detect_volume_viz_path')
        data = storage.read_array(in_path)
        return storage.write_cloud_volume(data, out_path, layer_type='segmentation', overwrite=overwrite)

    def process_nucleus_detect(self, key, overwrite=False):
        detect_path = (self.models.DetectVolume & key).fetch1('detect_volume_path')
        path = (self.models.NucleusDetect & key).fetch1('nucleus_detect_path')
        params = (self.models.NucleusDetectParams & key).fetch1()
        del params['nucleus_detect_params_name']
        detect_volume = storage.read_array(detect_path)
        data = detection.detect(detect_volume, **params)
        return data, storage.write_array(data, path, overwrite=overwrite)

    def process_nucleus_detect_viz(self, key, overwrite=False):
        in_path = (self.models.NucleusDetect & key).fetch1('nucleus_detect_path')
        out_path = (self.models.NucleusDetectViz & key).fetch1('nucleus_detect_viz_path')
        data = storage.read_array(in_path)
        return storage.write_cloud_volume(data, out_path, layer_type='segmentation', overwrite=overwrite)

    def process_nucleus_segment(self, key, overwrite=True):
        raw_path = (self.models.DetectVolume & key).fetch1('detect_volume_path')
        nucleus_mask_path = (self.models.NucleusDetect & key).fetch1('nucleus_detect_path')
        path = (self.models.NucleusSegment & key).fetch1('nucleus_segment_path')
        params = (self.models.NucleusSegmentParams & key).fetch1()
        del params['nucleus_segment_params_name']

        data_raw = storage.read_array(raw_path)
        data_nuc_detect = storage.read_array(nucleus_mask_path)
        data = segmentation.segment(data_raw, data_nuc_detect, **params)
        return data, storage.write_array(data, path, overwrite=overwrite)

    def process_nucleus_segment_viz(self, key, overwrite=False):
        in_path = (self.models.NucleusSegment & key).fetch1('nucleus_segment_path')
        out_path = (self.models.NucleusSegmentViz & key).fetch1('nucleus_segment_viz_path')
        data = storage.read_array(in_path)
        return storage.write_cloud_volume(data, out_path, layer_type='segmentation', overwrite=overwrite)

    def process_cell_body_segment(self, key, overwrite=True):
        nucleus_segment_path = (self.models.NucleusSegment & key).fetch1('nucleus_segment_path')
        path = (self.models.CellBodySegment & key).fetch1('cell_body_segment_path')
        params = (self.models.CellBodySegmentParams & key).fetch1()
        del params['cell_body_segment_params_name']

        data_nuc_seg = storage.read_array(nucleus_segment_path)
        data = segmentation.constant_dilation(data_nuc_seg, **params)
        return data, storage.write_array(data, path, overwrite=overwrite)

    def process_cell_body_segment_viz(self, key, overwrite=False):
        in_path = (self.models.CellBodySegment & key).fetch1('cell_body_segment_path')
        out_path = (self.models.CellBodySegmentViz & key).fetch1('cell_body_segment_viz_path')
        data = storage.read_array(in_path)
        return storage.write_cloud_volume(data, out_path, layer_type='segmentation', overwrite=overwrite)

    def process_analyze(self, key, overwrite=True):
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
        for key_rnd in (self.models.StitchRoundViz & key).fetch(as_dict=True, order_by='stitch_round'):
            name = '%(acquisition_name)s-R%(stitch_round)s-%(stitch_params_name)s' % key_rnd
            path = io.join(key_rnd['stitch_round_viz_path'], str(key_rnd['stitch_round']))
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
        register_viz = (self.models.RegisterViz & key).fetch1()
        text = '%(acquisition_name)s-%(stitch_params_name)s-%(register_params_name)s' % key
        paths = []
        rounds = (self.models.StitchRound & key).fetch('stitch_round', order_by='stitch_round')
        for rnd in rounds:
            path = io.join(register_viz['register_viz_path'], str(rnd))
            key_rnd = {**register_viz, 'stitch_round': rnd}
            name = '%(acquisition_name)s-R%(stitch_round)s-%(stitch_params_name)s-%(register_params_name)s' % key_rnd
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
        paths = []
        name = '-'.join(key[s] for s in ['stitch_params_name', 'register_params_name'])

        # path = (self.models.DetectVolumeViz & key).fetch1('detect_volume_path')
        # name += '-' + key['detect_volume_params_name']
        # paths.append((name, path))

        path = (self.models.NucleusDetectViz & key).fetch1('nucleus_detect_viz_path')
        name += '-' + key['nucleus_detect_params_name']
        paths.append((name, path))

        path = (self.models.NucleusSegmentViz & key).fetch1('nucleus_segment_viz_path')
        name += '-' + key['nucleus_segment_params_name']
        paths.append((name, path))

        path = (self.models.CellBodySegmentViz & key).fetch1('cell_body_segment_viz_path')
        name += '-' + key['cell_body_segment_params_name']
        paths.append((name, path))

        if path_sub:
            for idx, (_, path) in enumerate(paths):
                for patt, repl in path_sub.items():
                    path = path.replace(patt, repl)
                paths[idx][1] = path
        return name, paths
