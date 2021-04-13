"""Methods for creating numpy-backed local neuroglancer viewer states."""

import neuroglancer
import numpy as np

from starmap import viewer


def set_dims(state, resolution):
    state.dimensions = neuroglancer.CoordinateSpace(
        names=["x", "y", "z"], units="nm", scales=resolution
    )


def add_image(
    state, img, name=None, offset=(0, 0, 0), window=(0.001, 0.995), rng=(0.9, 0.99)
):
    assert img.ndim in {3, 4}
    assert len(offset) == 3

    assert len(window) == 2
    assert all(0 <= w <= 1 for w in window)

    assert len(rng) == 2
    assert all(0 <= r <= 1 for r in rng)

    if img.ndim == 3:
        img = img.reshape((1,) + img.shape)

    name = name or f"layer-{len(state.layers)}"
    offset = (0,) + tuple(offset)

    # Arrays are expected to be z,y,x but base coordiantes are x,y,z
    scales = [1] + list(reversed(1e9 * state.dimensions.scales))
    dimensions = neuroglancer.CoordinateSpace(
        names=["c^", "z", "y", "x"], units=["", "nm", "nm", "nm"], scales=scales
    )
    volume = neuroglancer.LocalVolume(
        data=img, dimensions=dimensions, voxel_offset=offset
    )

    ranges = []
    windows = []
    names = []
    for chn, data in enumerate(img):
        ranges.append(np.quantile(data, rng))
        windows.append(np.quantile(data, window))
        names.append(f"channel{chn}")
    shader = viewer.create_shader(ranges, windows, names)
    state.layers.append(name=name, layer=volume, shader=shader)


def add_labels(state, img, name=None, offset=(0, 0, 0)):
    assert img.ndim == 3
    assert len(offset) == 3

    name = name or f"layer-{len(state.layers)}"

    # Arrays are expected to be z,y,x but base coordiantes are x,y,z
    scales = list(reversed(1e9 * state.dimensions.scales))
    dimensions = neuroglancer.CoordinateSpace(
        names=["z", "y", "x"], units=["nm", "nm", "nm"], scales=scales
    )
    volume = neuroglancer.LocalVolume(
        data=img, dimensions=dimensions, voxel_offset=offset
    )
    state.layers.append(name=name, layer=volume)
