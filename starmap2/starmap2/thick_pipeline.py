"""Metadata interface for thin section pipeline."""
import os

import numpy as np

from starmap2 import analysis, detection, io, registration_lib, segmentation, stitch_lib, storage, viewer

# raw_data_path = raw_data.RawDataPath(dirname, round_names=None)
# fname_schema = raw_data_path.fname_schema()
# raw_schema = json.load(io.fopen(fname_schema, 'r'))
# schema = barcode.normalize_schema(raw_schema)


def process_stitch_round(models, stitch_round, overwrite=False):
    items = (models.StitchRoundData & stitch_round).fetch(as_dict=True)
    all_tasks = []
    for item in items:
        prefix = item['stitch_round_data_prefix']
        rnd = item['stitch_round']
        encoding = item['stitch_round_data_encodings']
        path = item['stitch_round_data_path']
        params = item['stitch_round_data_params']
        tasks = stitch_lib.stitch_round(prefix, rnd, encoding, path, overwrite=overwrite, **params)
        all_tasks.append(tasks)
    return all_tasks


def process_stitch_viz_round(models, stitch_viz, overwrite=False):
    items = (models.StitchVizRoundData & stitch_viz).fetch(as_dict=True)
    all_tasks = []
    for item in items:
        in_path = item['stitch_round_data_in_path']
        path = item['stitch_round_data_path']
        data = storage.read_array(in_path)
        storage.write_cloud_volume(data, path, layer_type='image', overwrite=overwrite)
    return all_tasks


def process_register(models, register, overwrite=True):
    item = (models.RegisterData & register).fetch(as_dict=True)
    stitch_paths = item['register_stitch_paths']
    path = item['register_path']
    params = item['register_params']

    data_stitch = storage.read_stitch(stitch_paths)
    data_reg, shift_orig, shift_smooth = registration_lib.register(data_stitch, **params)

    tasks = storage.write_array_all([data_reg, shift_orig, shift_smooth], path, overwrite=overwrite)
    return data_reg, tasks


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

# def _viz_process(api, key, layer_type, overwrite=False):
#     viz = api.get(key)
#     data = storage.read_array(viz.parent.path)
#     if layer_type == 'segmentation':
#         # astype removes attributes!
#         # https://github.com/pydata/xarray/pull/2070
#         if data.dtype == np.int64:
#             attrs = data.attrs
#             data = data.astype(np.uint64)
#             data.attrs = attrs
#         elif data.dtype == np.bool:
#             attrs = data.attrs
#             data = data.astype(np.uint8)
#             data.attrs = attrs
#     return storage.write_cloud_volume(data, viz.path, layer_type=layer_type, overwrite=overwrite)


def process_detect_and_segment(cell_body_segment, data_reg=None, overwrite=False):
    nucleus_segment = cell_body_segment.nucleus_segment
    nucleus_detect = nucleus_segment.nucleus_detect

    if data_reg is None:
        data_reg = storage.read_array(nucleus_detect.register.path)
        data_reg = data_reg.chunk({'y': 512, 'x': 512})

    # Cannot slice directly on non-indexed dimension `encoding`, so use where clause instead.
    # https://github.com/pydata/xarray/issues/2028
    # data_dapi = data_reg.sel(round=round_base, encoding=stain_base)
    # TODO: Move dapi extraction and backround subtraction to another stage.
    print('Selecting data for detection.  If you do not see "done selecting" soon, make sure to start a client')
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
    print('... done selecting')
    tasks = []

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

    return data_nuc_detect, data_nuc_seg, data_cell_body_seg, tasks


def process_analyze(analyze, data_reg=None, data_nuc_seg=None, data_cell_body_seg=None, overwrite=False):
    cell_body_segment = analyze.cell_body_segment
    nucleus_segment = cell_body_segment.nucleus_segment
    nucleus_detect = nucleus_segment.nucleus_detect
    register = nucleus_detect.register

    if data_reg is None:
        data_reg = storage.read_array(register.path)
    if data_nuc_seg is None:
        data_nuc_seg = storage.read_array(nucleus_segment.path)
    if data_cell_body_seg is None:
        data_cell_body_seg = storage.read_array(cell_body_segment.path)

    dfs_analysis = analysis.analyze(data_reg, data_nuc_seg, data_cell_body_seg, **analyze.params.as_dict())
    tasks = storage.write_df_all(dfs_analysis, analyze.path, overwrite=overwrite)
    return dfs_analysis, tasks


def process_detect_to_analyze(analyze, data_reg=None, overwrite=False):
    cell_body_segment = analyze.cell_body_segment
    tasks = []
    _, data_nuc_seg, data_cell_body_seg, tasks_ds = process_detect_and_segment(cell_body_segment, data_reg, overwrite)
    tasks.append(tasks_ds)
    dfs_analysis, tasks_analysis = process_analyze(analyze, data_reg, data_nuc_seg, data_cell_body_seg, overwrite=True)
    tasks.append(tasks_analysis)
    return dfs_analysis, tasks


def process_register_to_analyze(analyze, overwrite=False):
    register = analyze.cell_body_segment.nucleus_segment.nucleus_detect.register
    tasks = []
    data_reg, tasks_reg = process_register(register, overwrite)
    tasks.append(tasks_reg)
    dfs, tasks_ana = process_detect_to_analyze(analyze, data_reg=data_reg, overwrite=overwrite)
    tasks.append(tasks_ana)
    return dfs, tasks
