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


def stitch_viz(models, key):
    paths = []
    for key_rnd in (models.StitchRoundViz & key).fetch(as_dict=True, order_by='acquisition_round'):
        path = stitch_round_viz_path(key_rnd)
        paths.append(path)
    return viewer.get_payload(paths)


def stitch_round_viz(key_rnd):
    path = stitch_round_viz_path(key_rnd)
    return viewer.get_payload([path])


def stitch_round_viz_path(key_rnd):
    name = '%(acquisition_name)s-R%(acquisition_round)s-%(stitch_params_name)s' % key_rnd
    path = io.join(key_rnd['stitch_round_viz_viz_path'], str(key_rnd['acquisition_round']))
    return (name, path)


def register_viz(models, key, z_max=False):
    paths = register_viz_paths(models, key, z_max)
    return viewer.get_payload(paths)


def register_viz_paths(models, key, z_max=False):
    suffix = 'z_path' if z_max else 'path'
    text = key2text(key)
    paths = []
    reg_rnds = (models.RegisterShiftRound & key).fetch(as_dict=True, order_by='acquisition_round')
    for reg_rnd in reg_rnds:
        rnd = reg_rnd['acquisition_round']
        rnd_path = io.join(reg_rnd['register_shift_round_viz_' + suffix], str(rnd))
        rnd_text = '%s-R%d' % (text, rnd)
        paths.append((rnd_text, rnd_path))
    return paths


def segment_viz(models, key, z_max=False):
    paths = segment_viz_paths(models, key, z_max)
    return viewer.get_payload(paths)


def segment_viz_paths(models, key, z_max=False):
    suffix = 'z_path' if z_max else 'path'
    text = key2text(key)
    paths = []
    reg_rnds = (models.RegisterShiftRound & key).fetch(as_dict=True, order_by='acquisition_round')

    def tbl_paths(params_table, table, name, name2):
        rnd = (params_table & key).fetch1(f'{name}_round_base')
        reg_path = io.join(reg_rnds[rnd]['register_shift_round_viz_' + suffix], str(rnd))
        reg_text = text + f'-R{rnd}'
        seg_path = (table & key).fetch1(f'{name2}_viz_' + suffix)
        seg_path = io.join(seg_path, str(rnd))
        seg_text = text + f'-{name}'
        return [(reg_text, reg_path), (seg_text, seg_path)]

    paths = tbl_paths(models.NucleusSegmentParams, models.NucleusSegment, 'nucleus', 'nucleus_segment')
    paths += tbl_paths(models.CellSegmentParams, models.CellSegment, 'cell', 'cell_segment')
    paths += tbl_paths(models.CellSegmentParams, models.CellExpand, 'cell', 'cell_expand')
    return paths


def key2text(key):
    return ('%(acquisition_name)s-%(stitch_params_name)s-%(register_calc_stain_params_name)s-'
            '%(register_calc_comb_params_name)s-%(register_full_params_name)s' % key)
