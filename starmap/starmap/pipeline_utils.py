"""Common utilities for multiple piplines."""
import os

from starmap import io, raw_data, viewer


def add_acquisition(models, key):
    """Add an acquisition and its corresponding metadata from a schema dictionary."""

    acquisition_name, done_file = (models.AcquisitionDoneFile & key).fetch1('acquisition_name', 'acquisition_done_file')
    path = io.dirname(done_file)

    schema = raw_data.get_config(path, acquisition_name)
    barcode_map = schema.get('barcode_map')

    acq_key = key.copy()
    acq_key['acquisition_path'] = path
    acq_key['acquisition_barcode_map'] = barcode_map
    models.Acquisition.insert1(acq_key)

    for rnd, round_info in enumerate(schema['rounds']):
        rnd_key = key.copy()
        rnd_key['acquisition_round'] = rnd

        chn_key = rnd_key.copy()

        rnd_key['acquisition_round_kind'] = round_info['kind']
        models.Acquisition.AcquisitionRound.insert1(rnd_key)

        for channel, channel_info in enumerate(round_info['channels']):
            chn_key.update(
                dict(acquisition_channel=channel,
                     acquisition_channel_kind=channel_info.get('kind'),
                     acquisition_channel_wavelength_nm=channel_info.get('wavelength_nm'),
                     acquisition_channel_encoding=channel_info.get('encoding')))

            models.Acquisition.AcquisitionChannel.insert1(chn_key)


def add_acquisition_round(models, acquisition_name, rnd, prefix):
    acquisition_path = (models.Acquisition & {'acquisition_name': acquisition_name}).fetch1('acquisition_path')
    full_prefix = io.join(acquisition_path, prefix)
    metadata = raw_data.ims_metadata(full_prefix)
    stitch_params = raw_data.stitch_params(full_prefix)
    data = {
        'acquisition_name': acquisition_name,
        'acquisition_round': rnd,
        'acquisition_round_prefix': prefix,
        'acquisition_round_stitch_params': stitch_params,
        'acquisition_round_metadata': metadata,
    }
    models.AcquisitionRoundPrefix.insert1(data)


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
        path = f'{path_base}/{rnd_base}'
        if path_sub:
            for patt, repl in path_sub.items():
                path = path.replace(patt, repl)
        paths.append((name, path))

    return name, paths
