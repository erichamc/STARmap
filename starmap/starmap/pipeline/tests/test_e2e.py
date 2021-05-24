"""Tests for running all pipeline stages outside of pipeline framework."""
import pytest
import xarray as xr

from starmap import (
    featurization,
    quantification,
    registration,
    segmentation,
    storage,
)
from starmap.pipeline import pipeline_utils


@pytest.mark.slow  # about 150 seconds
@pytest.mark.gpu
@pytest.mark.bigdata
def test_e2e(testdata_big):
    data_stitch = storage.read_array(str(testdata_big / "20201028ofc200retro4v2.stamp"))

    data_base = data_stitch.sel(round=0)
    data_base = pipeline_utils.sel_coord(data_base, "encoding", "DAPI").squeeze(
        "channel"
    )

    comb_channels = [0, 1, 2, 4]
    data_comb = data_stitch.sel(round=range(6), channel=comb_channels)
    shifts_comb = registration.calculate_dot_shifts(data_comb, chn_base=1)
    shifts_comb = shifts_comb[..., 2, :3]

    data_reg = []

    shifts_comb_base = None
    for rnd in range(data_stitch.shape[0]):
        data_stitch_rnd = data_stitch.sel(round=rnd)
        data_rnd_base = pipeline_utils.sel_coord(
            data_stitch_rnd, "encoding", "DAPI"
        ).squeeze("channel")
        shifts_rnd = registration.calculate_shifts(data_base, data_rnd_base)
        shifts_rnd = shifts_rnd[..., :3]

        num_channels = len(data_stitch["channel"])
        shifts_rnd = xr.concat([shifts_rnd for _ in range(num_channels)], dim="channel")
        shifts_rnd["channel"] = range(num_channels)
        if rnd == 0:
            shifts_comb_base = shifts_rnd

        if rnd < 6:
            shifts = registration.combine_shifts(
                shifts_rnd, shifts_comb.sel(round=rnd), shifts_comb_base
            )
        else:
            shifts = shifts_rnd

        depth = (0, 5, 5)
        order = 3
        data_stitch_rnd, shifts = registration.align(data_stitch_rnd, shifts)
        data_reg_rnd = registration.apply_shifts(data_stitch_rnd, shifts, depth, order)
        data_reg.append(data_reg_rnd)
    data_reg = xr.concat(data_reg, "round")

    model_type = "cyto"
    diameter = 5
    gpu = True
    net_avg = False  # Testing only: less accurate, but faster.
    tile = False  # Testing only: less accurate, but faster.
    augment = False  # Default (less accurage, but faster)
    cellprob_threshold = 0

    data_nuc = data_reg.sel(round=[7])
    data_nuc = pipeline_utils.sel_coord(data_nuc, "encoding", "DAPI")

    # TODO: Use data with RNA stain for cell segmentation
    data_cell = data_reg.sel(round=[7])
    data_cell = pipeline_utils.sel_coord(data_nuc, "encoding", "DAPI")

    data_nuc_seg = segmentation.segment_nucleus_arr(
        data_nuc, model_type, diameter, gpu, net_avg, tile, cellprob_threshold, augment
    )
    data_cell_seg = segmentation.segment_cell_arr(
        data_cell, data_nuc, diameter, gpu, net_avg, tile, cellprob_threshold, augment
    )

    expand_fp = 100
    expand_iters = 3
    data_cell_expand_seg = segmentation.segment_dilation_arr(
        data_cell_seg, expand_fp, expand_iters
    )

    df_hulls = segmentation.find_hulls_arr(
        data_cell_expand_seg, diameter, expand_fp, expand_iters
    )
    assert df_hulls.shape[1] == 1

    # Hack to deal with encoding being a dask array here.
    data_reg["encoding"] = data_reg["encoding"].compute()

    df_com, df_signal = quantification.quantify_segments(
        data_reg, data_nuc_seg.squeeze(), data_cell_expand_seg.squeeze()
    )

    assert df_com.shape[1] == 4
    assert df_signal.shape[1] == 1

    featurize_minmass = 100
    featurize_diameter = 500
    featurize_separation = 500
    featurize_crop = 500
    result = featurization.featurize_combinatorial_xr(
        data_reg,
        featurize_diameter,
        featurize_minmass,
        featurize_separation,
        featurize_crop,
        {},
        5,
    )
    df_coords, df_signal, df_gene, df_barcode = result

    assert df_coords.shape[1] == 6
    assert df_signal.shape[1] == 3
    assert df_gene.shape[1] == 2
    assert df_barcode.shape[1] == 3
