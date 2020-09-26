"""Common utilities for multiple piplines."""
import os

from . import io
from . import viewer


def stitch_viz_link(models, key, viewer_url=None, path_sub=None, nb_display=False):
    if viewer_url is None:
        viewer_url = os.environ['STARMAP_VIEWER']

    paths = []
    for key_rnd in (models.StitchRoundViz & key).fetch(as_dict=True, order_by='acquisition_round'):
        name = '%(acquisition_name)s-R%(acquisition_round)s-%(stitch_params_name)s' % key_rnd
        path = io.join(key_rnd['stitch_round_viz_path'], str(key_rnd['acquisition_round']))
        if path_sub:
            for patt, repl in path_sub.items():
                path = path.replace(patt, repl)
        paths.append((name, path))
    if nb_display:
        text = '%(acquisition_name)s-%(stitch_params_name)s' % key
        viewer.nb_display_link(viewer_url, paths, text=text)
    else:
        viewer.get_url(viewer_url, paths)


def thick_register_viz_link(models, key, viewer_url=None, path_sub=None, nb_display=False):
    if viewer_url is None:
        viewer_url = os.environ['STARMAP_VIEWER']
    text, paths = thick_register_viz_paths(models, key, path_sub)
    if nb_display:
        viewer.nb_display_link(viewer_url, paths, text=text)
    else:
        return viewer.get_url(viewer_url, paths)


def thick_register_viz_paths(models, key, path_sub):
    register = (models.RegisterViz & key).fetch1()
    text = '%(acquisition_name)s-%(stitch_params_name)s-%(register_params_name)s' % key
    paths = []
    rounds = (models.StitchRound & key).fetch('acquisition_round', order_by='acquisition_round')
    for rnd in rounds:
        path = io.join(register['register_viz_path'], str(rnd))
        key_rnd = {**register, 'round': rnd}
        name = '%(acquisition_name)s-R%(round)s-%(stitch_params_name)s-%(register_params_name)s' % key_rnd
        if path_sub:
            for patt, repl in path_sub.items():
                path = path.replace(patt, repl)
        paths.append((name, path))
    return text, paths


def thick_segment_viz_link(models, key, viewer_url=None, path_sub=None, nb_display=False):
    if viewer_url is None:
        viewer_url = os.environ['STARMAP_VIEWER']
    name, paths = thick_segment_viz_paths(models, key, path_sub)
    if nb_display:
        viewer.nb_display_link(viewer_url, paths, text=name)
    else:
        return viewer.get_url(viewer_url, paths)


def thick_segment_viz_paths(models, key, path_sub=None):
    paths = []

    register = (models.RegisterViz & key).fetch1()

    text = '%(acquisition_name)s-%(stitch_params_name)s-%(register_params_name)s-%(nucleus_segment_params_name)s' % key

    def tbl_paths(params_table, table, name):
        rnd = (params_table & key).fetch1(f'{name}_round_base')
        reg_path = io.join(register['register_viz_path'], str(rnd))
        reg_text = text + f'-R{rnd}'
        seg_path = (table & key).fetch1(f'{name}_segment_viz_path')
        seg_path = io.join(seg_path, str(rnd))
        seg_text = text + f'-{name}'
        return [(reg_text, reg_path), (seg_text, seg_path)]

    paths = tbl_paths(models.NucleusSegmentParams, models.NucleusSegment, 'nucleus')
    paths += tbl_paths(models.CellSegmentParams, models.CellSegment, 'cell')
    return text, sub_paths(paths, path_sub)


def sub_paths(paths, path_sub):
    if not path_sub:
        return paths
    final_paths = []
    for text, path in paths:
        for patt, repl in path_sub.items():
            path = path.replace(patt, repl)
        final_paths.append((text, path))
    return final_paths
