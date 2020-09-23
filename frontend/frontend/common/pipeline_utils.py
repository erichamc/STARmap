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
    register = (models.Register & key).fetch1()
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
    rnd_base = (models.DetectVolumeParams & key).fetch1('round_base')

    name = '-'.join(key[s] for s in ['acquisition_name', 'stitch_params_name', 'register_params_name'])
    paths = []

    info = [
        (models.DetectVolume, 'detect_volume'),
        (models.NucleusSegment, 'nucleus_segment'),
        (models.CellBodySegment, 'cell_body_segment'),
    ]

    for tbl, stub in info:
        name += '-' + key[stub + '_params_name']
        path_base = (tbl & key).fetch1(stub + '_viz_path')
        path = io.join(path_base, str(rnd_base))
        if path_sub:
            for patt, repl in path_sub.items():
                path = path.replace(patt, repl)
        paths.append((name, path))

    return name, paths
