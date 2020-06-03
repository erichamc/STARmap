"""Routines common to standard and dot-based registration."""

import numpy as np


def nd_shift(img, shift, cval=0):
    """Simple integer pixel shifter."""
    # ndimage sub-pixel registration is super duper slow.
    # return ndimage.shift(img, shift, cval=cval)
    shift = np.round(shift).astype(np.int)
    result = np.roll(img, shift, axis=(0, 1, 2))
    shift_z = shift[0]
    if shift_z > 0:
        result[:shift_z] = cval
    elif shift_z < 0:
        result[shift_z:] = cval

    shift_y = shift[1]
    if shift_y > 0:
        result[:, :shift_y] = cval
    elif shift_y < 0:
        result[:, shift_y:] = cval

    shift_x = shift[2]
    if shift_x > 0:
        result[:, :, :shift_x] = cval
    elif shift_x < 0:
        result[:, :, shift_x:] = cval

    return result


def apply_shift_chunk(data, shift, max_shift_zyx=None):
    """Apply zyx shift to data, for use within blockwise context."""
    # Arrays are passed in with extra dimensions with length 1.  We remove those dimensions
    # and then add them back at the end.
    orig_shape = data.shape
    data = data.squeeze()
    shift = shift.squeeze()

    if max_shift_zyx is not None:
        assert len(shift) == len(max_shift_zyx)
        for i in range(len(shift)):
            shift[i] = np.clip(shift[i], -max_shift_zyx[i], max_shift_zyx[i])

    result = nd_shift(data, shift, cval=np.nan)
    return result.reshape(orig_shape)
