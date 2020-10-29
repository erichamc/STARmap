"""Common utilities for multiple piplines."""
import os

from starmap import io, raw_data, viewer


def add_acquisition(models, key):
    """Add an acquisition and its corresponding metadata from a schema dictionary."""
    acquisition_name, done_file = (models.AcquisitionDoneFile & key).fetch1('acquisition_name', 'acquisition_done_file')
    path = io.dirname(done_file)
    schema = raw_data.get_config(path, acquisition_name)
    acq_dct = dict(acquisition_path=path, acquisition_barcode_map=schema.get('barcode_map'))
    acq_key = {**key, **acq_dct}
    models.Acquisition.insert1(acq_key)

    for rnd, round_info in enumerate(schema['rounds']):
        rnd_dct = dict(acquisition_round=rnd, acquisition_round_kind=round_info['kind'])
        rnd_key = {**key, **rnd_dct}
        models.Acquisition.AcquisitionRound.insert1(rnd_key)

        for channel, channel_info in enumerate(round_info['channels']):
            chn_dct = dict(acquisition_round=rnd,
                           acquisition_channel=channel,
                           acquisition_channel_fluorophore=channel_info['fluorophore'],
                           acquisition_channel_encoding=channel_info['encoding'],
                           acquisition_channel_display=channel_info['display'],
                           acquisition_channel_kind=channel_info['kind'])
            chn_key = {**key, **chn_dct}
            models.Acquisition.AcquisitionChannel.insert1(chn_key)


def update_metadata_key(models, key):
    path = (models.Acquisition & key).fetch1('acquisition_path')
    prefix = (models.AcquisitionRoundPrefix & key).fetch1('acquisition_round_prefix')

    full_prefix = io.join(path, prefix)
    metadata = raw_data.ims_metadata(full_prefix)
    stitch_params = raw_data.stitch_params(full_prefix)

    key['acquisition_round_stitch_params'] = stitch_params
    key['acquisition_round_metadata'] = metadata
    return key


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
        return viewer.get_url(viewer_url, paths)


def thick_register_viz_link(models, key, viewer_url=None, path_sub=None, nb_display=False):
    if viewer_url is None:
        viewer_url = os.environ['STARMAP_VIEWER']
    text, paths = thick_register_viz_paths(models, key, path_sub)
    if nb_display:
        viewer.nb_display_link(viewer_url, paths, text=text)
    else:
        return viewer.get_url(viewer_url, paths)


def thick_register_viz_paths(models, key, path_sub):
    text = key2text(key)

    paths = []
    reg_rnds = (models.RegisterShiftRound & key).fetch(as_dict=True, order_by='acquisition_round')
    for reg_rnd in reg_rnds:
        rnd = reg_rnd['acquisition_round']
        rnd_path = io.join(reg_rnd['register_shift_round_viz_path'], str(rnd))
        rnd_text = '%s-R%d' % (text, rnd)
        paths.append((rnd_text, rnd_path))
    return text, sub_paths(paths, path_sub)


def thick_segment_viz_link(models, key, viewer_url=None, path_sub=None, nb_display=False):
    if viewer_url is None:
        viewer_url = os.environ['STARMAP_VIEWER']
    name, paths = thick_segment_viz_paths(models, key, path_sub)
    if nb_display:
        viewer.nb_display_link(viewer_url, paths, text=name)
    else:
        return viewer.get_url(viewer_url, paths)


def thick_segment_viz_paths(models, key, path_sub=None):
    text = key2text(key)

    paths = []
    reg_rnds = (models.RegisterShiftRound & key).fetch(as_dict=True, order_by='acquisition_round')

    def tbl_paths(params_table, table, name, name2):
        rnd = (params_table & key).fetch1(f'{name}_round_base')
        reg_path = io.join(reg_rnds[rnd]['register_shift_round_viz_path'], str(rnd))
        reg_text = text + f'-R{rnd}'
        seg_path = (table & key).fetch1(f'{name2}_viz_path')
        seg_path = io.join(seg_path, str(rnd))
        seg_text = text + f'-{name}'
        return [(reg_text, reg_path), (seg_text, seg_path)]

    paths = tbl_paths(models.NucleusSegmentParams, models.NucleusSegment, 'nucleus', 'nucleus_segment')
    paths += tbl_paths(models.CellSegmentParams, models.CellSegment, 'cell', 'cell_segment')
    paths += tbl_paths(models.CellSegmentParams, models.CellExpand, 'cell', 'cell_expand')
    return text, sub_paths(paths, path_sub)


def key2text(key):
    return ('%(acquisition_name)s-%(stitch_params_name)s-%(register_calc_stain_params_name)s-'
            '%(register_calc_comb_params_name)s-%(register_full_params_name)s' % key)


def sub_paths(paths, path_sub):
    if not path_sub:
        return paths
    final_paths = []
    for text, path in paths:
        for patt, repl in path_sub.items():
            path = path.replace(patt, repl)
        final_paths.append((text, path))
    return final_paths
