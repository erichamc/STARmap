"""Common utilities for multiple piplines."""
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


def stitch_viz(models, key, kind):
    paths = []
    for key_rnd in (models.StitchRoundViz & key).fetch(as_dict=True, order_by='acquisition_round'):
        path = stitch_round_viz_path(key_rnd, kind)
        paths.append(path)
    return viewer.get_payload(paths)


def stitch_round_viz(key_rnd, kind):
    path = stitch_round_viz_path(key_rnd, kind)
    return viewer.get_payload([path])


def stitch_round_viz_path(key_rnd, kind):
    if kind == '3d':
        column = 'stitch_round_viz_viz_path'
    elif kind == 'zmax':
        column = 'stitch_round_viz_viz_z_path'
    else:
        raise ValueError('Unknown viz kind: %s' % kind)
    name = '%(acquisition_name)s-R%(acquisition_round)s-%(stitch_params_name)s-' % key_rnd
    name += kind
    path = io.join(key_rnd[column], str(key_rnd['acquisition_round']))
    return (name, path)


def register_viz(models, key, kind):
    paths = register_viz_paths(models, key, kind)
    return viewer.get_payload(paths)


def register_viz_paths(models, key, kind):
    if kind == '3d':
        column = 'register_shift_round_viz_path'
    elif kind == 'zmax':
        column = 'register_shift_round_viz_z_path'
    else:
        raise ValueError('Unknown viz kind: %s' % kind)
    text = key2text(key)
    paths = []
    reg_rnds = (models.RegisterShiftRound & key).fetch(as_dict=True, order_by='acquisition_round')
    for reg_rnd in reg_rnds:
        rnd = reg_rnd['acquisition_round']
        rnd_path = io.join(reg_rnd[column], str(rnd))
        rnd_text = '%s-R%d' % (text, rnd)
        paths.append((rnd_text, rnd_path))
    return paths


def normalize_viz(models, key, kind):
    paths = normalize_viz_paths(models, key, kind)
    return viewer.get_payload(paths)


def normalize_viz_paths(models, key, kind):
    if kind == '3d':
        column = 'normalize_round_viz_path'
    elif kind == 'zmax':
        column = 'normalize_round_viz_z_path'
    else:
        raise ValueError('Unknown viz kind: %s' % kind)
    text = key2text(key)
    paths = []
    norm_rnds = (models.NormalizeRound & key).fetch(as_dict=True, order_by='acquisition_round')
    for norm_rnd in norm_rnds:
        rnd = norm_rnd['acquisition_round']
        rnd_path = io.join(norm_rnd[column], str(rnd))
        rnd_text = '%s-R%d' % (text, rnd)
        paths.append((rnd_text, rnd_path))
    return paths


def segment_viz(models, key, z_max=False):
    paths = segment_viz_paths(models, key, z_max)
    return viewer.get_payload(paths)


def segment_viz_paths(models, key, z_max=False):
    suffix = 'z_path' if z_max else 'path'
    text = key2text(key)
    reg_rnds = (models.RegisterShiftRound & key).fetch(as_dict=True, order_by='acquisition_round')

    # Nucleus stain and segment
    nucleus_rnd = (models.NucleusSegmentParams & key).fetch1('nucleus_round_base')
    nucleus_reg_path = io.join(reg_rnds[nucleus_rnd]['register_shift_round_viz_' + suffix], str(nucleus_rnd))
    nucleus_reg_text = text + f'-R{nucleus_rnd}'

    nucleus_seg_path = (models.NucleusSegment & key).fetch1('nucleus_segment_viz_' + suffix)
    nucleus_seg_path = io.join(nucleus_seg_path, str(nucleus_rnd))
    nucleus_seg_text = text + '-nuc-seg'

    # Cell stain and segment
    cell_rnd = (models.CellSegmentParams & key).fetch1('cell_round_base')
    cell_reg_path = io.join(reg_rnds[cell_rnd]['register_shift_round_viz_' + suffix], str(cell_rnd))
    cell_reg_text = text + f'-R{cell_rnd}'

    cell_seg_path = (models.CellSegment & key).fetch1('cell_segment_viz_' + suffix)
    cell_seg_path = io.join(cell_seg_path, str(cell_rnd))
    cell_seg_text = text + '-cell-seg'

    # Cell expand
    cell_expand_seg_path = (models.CellExpand & key).fetch1('cell_expand_viz_' + suffix)
    cell_expand_seg_path = io.join(cell_expand_seg_path, str(cell_rnd))
    cell_expand_seg_text = text + '-cell-expand'

    return [
        (nucleus_seg_text, nucleus_seg_path),
        (cell_seg_text, cell_seg_path),
        (cell_expand_seg_text, cell_expand_seg_path),
        (nucleus_reg_text, nucleus_reg_path),
        (cell_reg_text, cell_reg_path),
    ]


def key2text(key):
    return ('%(acquisition_name)s-%(stitch_params_name)s-%(register_calc_stain_params_name)s-'
            '%(register_calc_comb_params_name)s-%(register_full_params_name)s' % key)
