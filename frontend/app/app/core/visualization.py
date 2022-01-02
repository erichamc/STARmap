from app.core import viewer


class VisualizationError(Exception):
    """Error creating Visualization payload."""


class MultiRoundViz:
    def __init__(self, model, chn_model, col_prefix):
        self.model = model
        self.chn_model = chn_model
        self.col_prefix = col_prefix

    def full_viz(self, key, kind):
        key_rnds = (self.model & key).fetch(as_dict=True, order_by="acquisition_round")
        paths = [self.make_path(key_rnd, kind) for key_rnd in key_rnds]
        return viewer.viewer_state(paths)

    def round_viz(self, key_rnd, kind):
        path = self.make_path(key_rnd, kind)
        return viewer.viewer_state([path])

    def make_path(self, key_rnd, kind):
        if kind == "3d":
            col_prefix = self.col_prefix
        elif kind == "zmax":
            col_prefix = f"{self.col_prefix}_z"
        else:
            raise ValueError("Unknown viz kind: %s" % kind)

        model_restrict = {k: key_rnd[k] for k in self.model.primary_key}

        model_key_rnd = (self.model & model_restrict).fetch1()
        path = model_key_rnd[f"{col_prefix}_path"]
        hist = model_key_rnd[f"{col_prefix}_hist"]

        chn_names = channel_names(self.chn_model & model_key_rnd)

        rnd = key_rnd["acquisition_round"]
        name = key2text(model_key_rnd) + f"-r{rnd}-{kind}"

        return (name, path, chn_names, hist)


def segment_viz(models, key, kind):
    paths = segment_viz_paths(models, key, kind)
    return viewer.viewer_state(paths)


def segment_viz_paths(models, key, kind):
    if kind == "3d":
        suffix = ""
    elif kind == "zmax":
        suffix = "_z"
    else:
        raise ValueError("Unknown viz kind: %s" % kind)

    text = key2text(key)
    reg_rnds = (models.RegisterConvertRound & key).fetch(
        as_dict=True, order_by="acquisition_round"
    )

    acq_key = {"acquisition_name": key["acquisition_name"]}
    enc_query = models.Acquisition.AcquisitionChannel & acq_key
    cell_rnd = encoding_first_round(enc_query, "RNA")
    nuc_rnd = encoding_first_round(enc_query, "DAPI")

    chn_query = models.Acquisition.AcquisitionChannel & key

    # Nucleus stain and segment
    nucleus_reg_col = "register_convert_round_viz" + suffix
    nucleus_reg_path = reg_rnds[nuc_rnd][nucleus_reg_col + "_path"]
    nucleus_reg_hist = reg_rnds[nuc_rnd][nucleus_reg_col + "_hist"]
    nucleus_reg_text = text + f"-R{nuc_rnd}"

    nucleus_seg_col = "nucleus_segment_convert_viz" + suffix + "_path"
    nucleus_seg_path = (models.NucleusSegmentConvert & key).fetch1(nucleus_seg_col)
    nucleus_seg_text = text + "-nuc-seg"
    nucleus_channels = channel_names(chn_query & {"acquisition_round": nuc_rnd})

    # Cell stain and segment
    cell_reg_col = "register_convert_round_viz" + suffix
    cell_reg_path = reg_rnds[cell_rnd][cell_reg_col + "_path"]
    cell_reg_hist = reg_rnds[cell_rnd][cell_reg_col + "_hist"]
    cell_reg_text = text + f"-R{cell_rnd}"

    cell_seg_col = "cell_segment_convert_viz" + suffix + "_path"
    cell_seg_path = (models.CellSegmentConvert & key).fetch1(cell_seg_col)
    cell_seg_text = text + "-cell-seg"
    cell_channels = channel_names(chn_query & {"acquisition_round": cell_rnd})

    # Cell expand
    cell_expand_seg_col = "cell_expand_convert_viz" + suffix + "_path"
    cell_expand_seg_path = (models.CellExpandConvert & key).fetch1(cell_expand_seg_col)
    cell_expand_seg_text = text + "-cell-expand"

    return [
        (nucleus_seg_text, nucleus_seg_path, ["nuc_seg"], None),
        (cell_seg_text, cell_seg_path, ["cell_seg"], None),
        (cell_expand_seg_text, cell_expand_seg_path, cell_channels, None),
        (nucleus_reg_text, nucleus_reg_path, nucleus_channels, nucleus_reg_hist),
        (cell_reg_text, cell_reg_path, cell_channels, cell_reg_hist),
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


def channel_names(acquisition_channel):
    def chname(fluorophore, encoding):
        if encoding is None:
            return fluorophore
        if encoding == "combinatorial":
            return f"{fluorophore}_combinatorial"
        return encoding

    data = acquisition_channel.fetch(
        "fluorophore",
        "acquisition_channel_encoding",
        order_by="acquisition_channel",
    )
    return [chname(f, e) for f, e in zip(*data)]


def encoding_first_round(acquisition_channel, encoding):
    query = acquisition_channel & {"acquisition_channel_encoding": encoding}
    rnds = query.fetch("acquisition_round", order_by="acquisition_round")
    if not len(rnds):
        raise VisualizationError(
            "Could not find %s in table:\n%s" % (encoding, acquisition_channel)
        )
    return rnds[0]
