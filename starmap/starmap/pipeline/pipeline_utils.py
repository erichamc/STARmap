"""Common utilities for multiple piplines."""
import logging

from starmap import io, viewer
from starmap.storage import raw_data

logger = logging.getLogger(__name__)


def add_acquisition(models, key):
    """Add an acquisition and its corresponding metadata from a schema dictionary."""
    acquisition_name, done_file = (models.AcquisitionDoneFile & key).fetch1(
        "acquisition_name", "acquisition_done_file"
    )
    path = io.dirname(done_file)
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
    full_prefix = io.join(path, prefix)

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


def make_readable_tiff_path(key, tp):
    """Add helpful filename prefix to tiffs that are downloaded."""
    dirname = io.dirname(tp)
    basename = io.basename(tp)
    acq = key["acquisition_name"]
    if "acquisition_round" in key:
        rnd = key["acquisition_round"]
        basename = f"{acq}-R{rnd}-{basename}.tiff"
    else:
        basename = f"{acq}-{basename}.tiff"
    return io.join(dirname, basename)


class MultiRoundViz:
    def __init__(self, model, chn_model, col_prefix):
        self.model = model
        self.chn_model = chn_model
        self.col_prefix = col_prefix

    def full_viz(self, key, kind):
        key_rnds = (self.model & key).fetch(as_dict=True, order_by="acquisition_round")
        paths = [self.make_path(key_rnd, kind) for key_rnd in key_rnds]
        return viewer.get_payload(paths)

    def round_viz(self, key_rnd, kind):
        path = self.make_path(key_rnd, kind)
        return viewer.get_payload([path])

    def make_path(self, key_rnd, kind):
        if kind == "3d":
            column = f"{self.col_prefix}_path"
        elif kind == "zmax":
            column = f"{self.col_prefix}_z_path"
        else:
            raise ValueError("Unknown viz kind: %s" % kind)
        key_rnd = (self.model & key_rnd).fetch1()
        ch_names = (self.chn_model & key_rnd).channel_names()
        rnd = key_rnd["acquisition_round"]
        name = key2text(key_rnd) + f"-r{rnd}-{kind}"
        return (name, key_rnd[column], ch_names)


def segment_viz(models, key, z_max=False):
    paths = segment_viz_paths(models, key, z_max)
    return viewer.get_payload(paths)


def segment_viz_paths(models, key, z_max=False):
    suffix = "z_path" if z_max else "path"
    text = key2text(key)
    reg_rnds = (models.RegisterConvertRound & key).fetch(
        as_dict=True, order_by="acquisition_round"
    )

    chn_query = models.Acquisition.AcquisitionChannel & key

    # Nucleus stain and segment
    nucleus_rnd, nucleus_stain = (models.NucleusSegmentParams & key).fetch1(
        "nucleus_round_base", "nucleus_stain_base"
    )
    nucleus_reg_path = reg_rnds[nucleus_rnd]["register_convert_round_viz_" + suffix]
    nucleus_reg_text = text + f"-R{nucleus_rnd}"

    nucleus_seg_path = (models.NucleusSegmentConvert & key).fetch1(
        "nucleus_segment_convert_viz_" + suffix
    )
    nucleus_seg_text = text + "-nuc-seg"
    nucleus_channels = (chn_query & {"acquisition_round": nucleus_rnd}).channel_names()

    # Cell stain and segment
    cell_rnd, cell_stain = (models.CellSegmentParams & key).fetch1(
        "cell_round_base", "cell_stain_base"
    )
    cell_reg_path = reg_rnds[cell_rnd]["register_convert_round_viz_" + suffix]
    cell_reg_text = text + f"-R{cell_rnd}"

    cell_seg_path = (models.CellSegmentConvert & key).fetch1(
        "cell_segment_convert_viz_" + suffix
    )
    cell_seg_text = text + "-cell-seg"
    cell_channels = (chn_query & {"acquisition_round": cell_rnd}).channel_names()

    # Cell expand
    cell_expand_seg_path = (models.CellExpandConvert & key).fetch1(
        "cell_expand_convert_viz_" + suffix
    )
    cell_expand_seg_text = text + "-cell-expand"

    return [
        (nucleus_seg_text, nucleus_seg_path, ["nuc_seg"]),
        (cell_seg_text, cell_seg_path, ["cell_seg"]),
        (cell_expand_seg_text, cell_expand_seg_path, cell_channels),
        (nucleus_reg_text, nucleus_reg_path, nucleus_channels),
        (cell_reg_text, cell_reg_path, cell_channels),
    ]


def key2text(key):
    ordered_names = [
        "acquisition_name",
        "preprocess_params_name",
        "stitch_params_name",
        "register_stain_params_name",
        "register_comb_params_name",
        "register_full_params_name",
        "normalize_params_name",
        "nucleus_segment_params_name",
        "cell_segment_params_name",
        "cell_expand_params_name",
    ]
    return "-".join(key[name] for name in ordered_names if name in key)
