"""Tests for running all pipeline stages outside of pipeline framework."""
import dask
import dask.array as da
import pytest
import numpy as np
from scipy import ndimage

from starmap import (
    featurization,
    quantification,
    registration,
    segmentation,
    storage,
)


@pytest.mark.slow  # about 150 seconds
@pytest.mark.gpu
def test_e2e(testdata_big):
    data_stitch = storage.read_array(
        str(testdata_big / "pipeline" / "20201028ofc200retro4v2")
    )
    data_stitch = data_stitch.rechunk((1, 1, -1, -1, -1))

    comb_rnd = [0, 1, 2, 3, 4, 5]
    comb_chan = [0, 1, 2, 4]
    comb_chan_base = 1
    dapi = 3

    data_base = data_stitch[0, dapi]

    shifts = []
    for rnd in range(data_stitch.shape[0]):
        shifts_stain = registration.calculate_shifts(data_base, data_stitch[rnd, dapi])
        shifts.append(shifts_stain)
    shifts = da.stack(shifts)

    # Multi-dim fancy indexing not supported in dask
    # data_comb = data_stitch[comb_rnd, comb_chan]
    data_comb = data_stitch[comb_rnd][:, comb_chan]
    shifts_comb = registration.calculate_dot_shifts(data_comb, comb_chan_base)

    data_reg = []
    for rnd in range(data_stitch.shape[0]):
        shifts_shape = (data_stitch.shape[1],) + shifts[rnd].shape
        shifts_rnd = np.broadcast_to(shifts[rnd], shifts_shape)

        if rnd <= comb_rnd[-1]:
            shifts_rnd[comb_chan] = shifts_comb[rnd] + shifts[comb_rnd[0]]

        depth = (0, 5, 5)
        data_reg_rnd = registration.apply_shifts(data_stitch[rnd], shifts_rnd, depth)
        data_reg.append(data_reg_rnd)

    data_reg = da.stack(data_reg)

    diameter = (50, 50, 50)

    data_nuc = data_reg[7, dapi]
    # TODO: Get newere testdata with RNA stain for cell segmentation
    data_cell = data_reg[7, dapi]

    data_nuc_seg = segmentation.segment_nucleus(
        data_nuc, "cyto", diameter, fast_mode=True
    )
    data_cell_seg = segmentation.segment_cell(
        data_cell, data_nuc, diameter, fast_mode=True
    )

    footprint = ndimage.generate_binary_structure(3, 1)
    data_exp_seg = segmentation.segment_dilation(data_cell_seg, footprint, iterations=3)

    df_hulls = segmentation.find_hulls(data_exp_seg, depth=(50, 50, 50))
    assert df_hulls.shape[1] == 1

    ddf_com = quantification.quantify_com(data_nuc_seg, data_exp_seg)
    ddf_signal = quantification.quantify_signal(data_reg, data_nuc_seg, data_exp_seg)
    assert ddf_com.shape[1] == 4
    assert ddf_signal.dtype == np.float32

    df_coords, df_comb, df_gene, df_barcode = featurization.featurize_combinatorial(
        data_reg,
        diameter=(49, 49, 49),
        minmass=100,
        separation=(5, 5, 5),
        crop=(5, 5, 5),
        barcode_to_gene={},
        confidence_threshold=5,
    )

    assert df_coords.shape[1] == 6
    assert df_comb.shape[1] == 3
    assert df_gene.shape[1] == 2
    assert df_barcode.shape[1] == 3
