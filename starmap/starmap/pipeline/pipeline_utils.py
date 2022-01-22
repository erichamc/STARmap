"""Common utilities for multiple piplines."""
import logging

from starmap import storage
from starmap.utils import os_lib

logger = logging.getLogger(__name__)


class PipelineUtils(Exception):
    """Error handling pipeline metadata."""


def add_acquisition(models, key):
    """Add an acquisition and its corresponding metadata from a schema dictionary."""
    acquisition_name, done_file = (models.AcquisitionDoneFile & key).fetch1(
        "acquisition_name", "acquisition_done_file"
    )
    path = os_lib.dirname(done_file)
    schema = storage.get_config(path, acquisition_name)
    if schema is None:
        logger.error("Done file does not correspond to final JSON file")

    acq_dct = dict(
        acquisition_path=path,
        acquisition_barcode_map=schema.get("barcode_map"),
        **schema["meta"],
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
    name, path = (models.Acquisition & key).fetch1(
        "acquisition_name", "acquisition_path"
    )
    round_prefix = (models.AcquisitionRoundPrefix & key).fetch1(
        "acquisition_round_prefix"
    )

    tiff_imaging_path = os_lib.join(path, f"{name}.imaging.json")
    is_tiff_data = os_lib.exists(tiff_imaging_path)

    if is_tiff_data:
        imaging_metadata = storage.tiff_metadata(path, name)
    else:
        imaging_metadata = storage.ims_metadata(path, round_prefix)

    key["acquisition_round_stitch_params"] = imaging_metadata.stitch_params
    key["acquisition_round_layout"] = imaging_metadata.layout
    key["acquisition_round_resolution"] = imaging_metadata.resolution
    key["acquisition_round_shape"] = imaging_metadata.shape
    key["acquisition_round_num_channels"] = imaging_metadata.num_channels
    key["acquisition_round_dtype"] = imaging_metadata.dtype
    key["acquisition_round_fov_len"] = imaging_metadata.fov_len
    key["acquisition_round_displacement"] = imaging_metadata.displacement
    return key


def update_default_durations(dct):
    run_on_scheduler(_update_default_durations, dct)


def refresh_dask_config():
    run_on_scheduler(_refresh_dask_config)


def run_on_scheduler(func, *args, **kwargs):
    try:
        import distributed

        client = distributed.get_client()
        client.run_on_scheduler(func, *args, **kwargs)
    except ValueError:
        func(*args, **kwargs)


def _update_default_durations(dct):
    import dask

    prefix = "distributed.scheduler.default-task-durations"
    full_dct = {f"{prefix}.{k}": v for k, v in dct.items()}
    dask.config.set(full_dct)


def _refresh_dask_config():
    import dask

    dask.config.refresh()
