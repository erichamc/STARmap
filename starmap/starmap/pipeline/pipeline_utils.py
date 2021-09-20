"""Common utilities for multiple piplines."""
import logging

from starmap.storage import raw_data
from starmap.utils import os_lib

logger = logging.getLogger(__name__)


def add_acquisition(models, key):
    """Add an acquisition and its corresponding metadata from a schema dictionary."""
    acquisition_name, done_file = (models.AcquisitionDoneFile & key).fetch1(
        "acquisition_name", "acquisition_done_file"
    )
    path = os_lib.dirname(done_file)
    schema = raw_data.get_config(path, acquisition_name)
    if schema is None:
        logger.info("Done file does not correspond to final JSON file")
    acq_dct = dict(
        acquisition_path=path, acquisition_barcode_map=schema.get("barcode_map")
    )
    acq_key = {**key, **acq_dct}
    models.Acquisition.insert1(acq_key)

    for rnd, round_info in enumerate(schema["rounds"]):
        rnd_dct = dict(acquisition_round=rnd, acquisition_round_kind=round_info["kind"])
        rnd_key = {**key, **rnd_dct}
        models.Acquisition.AcquisitionRound.insert1(rnd_key)

        for channel, channel_info in enumerate(round_info["channels"]):
            chn_dct = dict(
                acquisition_round=rnd,
                acquisition_channel=channel,
                fluorophore=channel_info["fluorophore"],
                acquisition_channel_encoding=channel_info["encoding"],
            )
            chn_key = {**key, **chn_dct}
            models.Acquisition.AcquisitionChannel.insert1(chn_key)


def update_metadata_key(models, key):
    path = (models.Acquisition & key).fetch1("acquisition_path")
    prefix = (models.AcquisitionRoundPrefix & key).fetch1("acquisition_round_prefix")
    full_prefix = os_lib.join(path, prefix)

    layout, resolution, shape, num_channels, dtype, fov_len = raw_data.ims_metadata(
        full_prefix
    )
    key["acquisition_round_layout"] = layout
    key["acquisition_round_resolution"] = resolution
    key["acquisition_round_shape"] = shape
    key["acquisition_round_num_channels"] = num_channels
    key["acquisition_round_dtype"] = dtype
    key["acquisition_round_fov_len"] = fov_len

    key["acquisition_round_stitch_params"] = raw_data.stitch_params(full_prefix)
    return key
