"""Processing library for thick section pipeline."""
from starmap2 import analysis, detection, registration_lib, segmentation, stitch_lib, storage


# raw_data_path = raw_data.RawDataPath(dirname, round_names=None)
# fname_schema = raw_data_path.fname_schema()
# raw_schema = json.load(io.fopen(fname_schema, 'r'))
# schema = barcode.normalize_schema(raw_schema)
class ThickPipelineError(Exception):
    pass


def process_stitch_round(models, key, overwrite=False):
    rnd = key['stitch_round']
    prefix = (models.AcquisitionRoundPrefix & key & {'acquisition_round': rnd}).fetch1('acquisition_round_prefix')
    encoding_query = models.Acquisition.AcquisitionChannel & key & {'acquisition_round': rnd}
    encoding = encoding_query.fetch('acquisition_channel_encoding', order_by='acquisition_channel')
    path = (models.StitchRound & key).fetch1('stitch_round_path')
    params = (models.StitchParams & key).fetch1()
    del params['stitch_params_name']
    return stitch_lib.stitch_round(prefix, rnd, encoding, path, overwrite=overwrite, **params)


def process_stitch_round_viz(models, key, overwrite=False):
    in_path = (models.StitchRound & key).fetch1('stitch_round_path')
    out_path = (models.StitchRoundViz & key).fetch1('stitch_round_viz_path')
    data = storage.read_array(in_path)
    return storage.write_cloud_volume(data, out_path, layer_type='image', overwrite=overwrite)


def process_register(models, key, overwrite=True):
    stitch_paths = (models.StitchRound & key).fetch('stitch_round_path', order_by='stitch_round')
    path = (models.Register & key).fetch1('register_path')
    params = (models.RegisterParams & key).fetch1()
    del params['register_params_name']
    data_stitch = storage.read_stitch(stitch_paths)
    data_reg, shift_orig, shift_smooth = registration_lib.register(data_stitch, **params)
    tasks = storage.write_array_all([data_reg, shift_orig, shift_smooth], path, overwrite=overwrite)
    return data_reg, tasks


def process_register_viz(models, key, overwrite=False):
    in_path = (models.Register & key).fetch1('register_path')
    out_path = (models.RegisterViz & key).fetch1('register_viz_path')
    data = storage.read_array(in_path)
    return storage.write_cloud_volume(data, out_path, layer_type='image', overwrite=overwrite)


def process_detect_volume(models, key, overwrite=False):
    reg_path = (models.Register & key).fetch1('register_path')
    path = (models.DetectVolume & key).fetch1('detect_volume_path')
    params = (models.DetectVolumeParams & key).fetch1()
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


def process_nucleus_detect(models, key, overwrite=False):
    detect_path = (models.DetectVolume & key).fetch1('detect_volume_path')
    path = (models.NucleusDetect & key).fetch1('nucleus_detect_path')
    params = (models.NucleusDetectParams & key).fetch1()
    del params['nucleus_detect_params_name']
    detect_volume = storage.read_array(detect_path)
    data = detection.detect(detect_volume, **params)
    return data, storage.write_array(data, path, overwrite=overwrite)


def process_nucleus_detect_viz(models, key, overwrite=False):
    in_path = (models.NucleusDetect & key).fetch1('nucleus_detect_path')
    out_path = (models.NucleusDetectViz & key).fetch1('nucleus_detect_viz_path')
    data = storage.read_array(in_path)
    return storage.write_cloud_volume(data, out_path, layer_type='segmentation', overwrite=overwrite)


def process_nucleus_segment(models, key, overwrite=True):
    raw_path = (models.DetectVolume & key).fetch1('detect_volume_path')
    nucleus_mask_path = (models.NucleusDetect & key).fetch1('nucleus_detect_path')
    path = (models.NucleusSegment & key).fetch1('nucleus_segment_path')
    params = (models.NucleusSegmentParams & key).fetch1()
    del params['nucleus_segment_params_name']

    data_raw = storage.read_array(raw_path)
    data_nuc_detect = storage.read_array(nucleus_mask_path)
    data = segmentation.segment(data_raw, data_nuc_detect, **params)
    return data, storage.write_array(data, path, overwrite=overwrite)


def process_nucleus_segment_viz(models, key, overwrite=False):
    in_path = (models.NucleusSegment & key).fetch1('nucleus_segment_path')
    out_path = (models.NucleusSegmentViz & key).fetch1('nucleus_segment_viz_path')
    data = storage.read_array(in_path)
    return storage.write_cloud_volume(data, out_path, layer_type='segmentation', overwrite=overwrite)


def process_cell_body_segment(models, key, overwrite=True):
    nucleus_segment_path = (models.NucleusSegment & key).fetch1('nucleus_segment_path')
    path = (models.CellBodySegment & key).fetch1('cell_body_segment_path')
    params = (models.CellBodySegmentParams & key).fetch1()
    del params['cell_body_segment_params_name']

    data_nuc_seg = storage.read_array(nucleus_segment_path)
    data = segmentation.constant_dilation(data_nuc_seg, **params)
    return data, storage.write_array(data, path, overwrite=overwrite)


def process_cell_body_segment_viz(models, key, overwrite=False):
    in_path = (models.CellBodySegment & key).fetch1('cell_body_segment_path')
    out_path = (models.CellBodySegmentViz & key).fetch1('cell_body_segment_viz_path')
    data = storage.read_array(in_path)
    return storage.write_cloud_volume(data, out_path, layer_type='segmentation', overwrite=overwrite)


def process_analyze(models, key, overwrite=True):
    reg_path = (models.Register & key).fetch1('register_path')
    nuc_seg_path = (models.NucleusSegment & key).fetch1('nucleus_segment_path')
    cb_seg_path = (models.CellBodySegment & key).fetch1('cell_body_segment_path')
    path = (models.Analyze & key).fetch1('analyze_path')
    params = (models.AnalyzeParams & key).fetch1()
    del params['analyze_params_name']

    data_reg = storage.read_array(reg_path)
    data_nuc_seg = storage.read_array(nuc_seg_path)
    data_cb_seg = storage.read_array(cb_seg_path)

    dfs_analysis = analysis.analyze(data_reg, data_nuc_seg, data_cb_seg, **params)
    tasks = storage.write_df_all(dfs_analysis, path, overwrite=overwrite)
    return dfs_analysis, tasks


#     def stitch_viz_link(self, stitch_viz_key, viewer_url=None, path_sub=None, nb_display=False):
#         if viewer_url is None:
#             viewer_url = os.environ['STARMAP_VIEWER']
#         stitch_viz = self.api.stitch_viz.get(stitch_viz_key)
#         acq_name = stitch_viz.stitch.acquisition.name
#         paths = []
#         for stitch_viz_round in stitch_viz.rounds:
#             name = '%s-R%s-%s' % (acq_name, stitch_viz_round.rnd, stitch_viz.stitch.params.name)
#             path = io.join(stitch_viz_round.path, str(stitch_viz_round.rnd))
#             if path_sub:
#                 for patt, repl in path_sub.items():
#                     path = path.replace(patt, repl)
#             paths.append((name, path))
#         if nb_display:
#             text = '%s-%s' % (acq_name, stitch_viz.stitch.params.name)
#             viewer.nb_display_link(viewer_url, paths, text=text)
#         else:
#             viewer.get_url(viewer_url, paths)

#     def register_viz_link(self, register_viz_key, viewer_url=None, path_sub=None, nb_display=False):
#         if viewer_url is None:
#             viewer_url = os.environ['STARMAP_VIEWER']
#         text, paths = self.register_viz_paths(register_viz_key, path_sub)
#         if nb_display:
#             viewer.nb_display_link(viewer_url, paths, text=text)
#         else:
#             return viewer.get_url(viewer_url, paths)

#     def register_viz_paths(self, register_viz_key, path_sub):
#         register_viz = self.api.register_viz.get(register_viz_key)
#         register = register_viz.parent
#         stitch = register.stitch
#         acquisition = stitch.acquisition
#         text = '%s-%s-%s' % (acquisition.name, stitch.params.name, register.params.name)
#         paths = []
#         for rnd in range(len(acquisition.rounds)):
#             name = '%s-R%s-%s-%s' % (acquisition.name, rnd, stitch.params.name, register.params.name)
#             path = io.join(register_viz.path, str(rnd))
#             if path_sub:
#                 for patt, repl in path_sub.items():
#                     path = path.replace(patt, repl)
#             paths.append((name, path))
#         return text, paths

#     def segment_viz_link(self, cell_body_segment_viz_key, viewer_url=None, path_sub=None, nb_display=False):
#         if viewer_url is None:
#             viewer_url = os.environ['STARMAP_VIEWER']
#         name, paths = self.segment_viz_paths(cell_body_segment_viz_key, path_sub)
#         if nb_display:
#             viewer.nb_display_link(viewer_url, paths, text=name)
#         else:
#             return viewer.get_url(viewer_url, paths)

#     def segment_viz_paths(self, cell_body_segment_viz_key, path_sub=None):
#         cell_body_segment_viz = self.api.cell_body_segment_viz.get(cell_body_segment_viz_key)
#         cell_body_segment = cell_body_segment_viz.parent
#         nucleus_segment = cell_body_segment.nucleus_segment
#         nucleus_detect = nucleus_segment.nucleus_detect
#         register = nucleus_detect.register

#         name, paths = self.register_viz_paths(register.viz.key, path_sub)

#         for element in [nucleus_detect, nucleus_segment, cell_body_segment]:
#             name = '-'.join([name, element.params.name])
#             # TODO: Have viz creator store round, channel, stain metadata and use here
#             path = io.join(element.viz.path, '0')
#             if path_sub:
#                 for patt, repl in path_sub.items():
#                     path = path.replace(patt, repl)
#             paths.append((name, path))
#         return name, paths
