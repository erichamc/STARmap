"""Common utilities for multiple piplines."""
import os

from starmap import io, raw_data, viewer


def add_acquisition(models, key):
    """Add an acquisition and its corresponding metadata from a schema dictionary."""
    name = key['acquisition_name']
    done_file = (models.AcquisitionDoneFile & key).fetch1('acquisition_done_file')

    path = io.dirname(done_file)
    schema = raw_data.get_config(path)
    barcode_map = schema.get('barcode_map')

    models.Acquisition.insert1(dict(acquisition_name=name, acquisition_path=path, acquisition_barcode_map=barcode_map))

    for rnd, round_info in enumerate(schema['rounds']):
        models.Acquisition.AcquisitionRound.insert1(
            dict(acquisition_name=name, acquisition_round=rnd, acquisition_round_kind=round_info['kind']))
        for channel, channel_info in enumerate(round_info['channels']):
            models.Acquisition.AcquisitionChannel.insert1(
                dict(acquisition_name=name,
                     acquisition_round=rnd,
                     acquisition_channel=channel,
                     acquisition_channel_kind=channel_info.get('kind'),
                     acquisition_channel_wavelength_nm=channel_info.get('wavelength_nm'),
                     acquisition_channel_encoding=channel_info.get('encoding')))
    return path, barcode_map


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
