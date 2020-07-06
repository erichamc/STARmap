"""Common utilities for multiple piplines."""


def add_acquisition(models, name, path, schema):
    """Add an acquisition and its corresponding metadata from a schema dictionary."""
    models.Acquisition.insert1(
        dict(acquisition_name=name, acquisition_path=path, acquisition_barcode_map=schema.get('barcode_map')))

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
