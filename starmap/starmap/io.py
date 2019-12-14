"""I/O routines for StarMap."""

import cloudvolume
import numpy as np
import tinybrain


def to_cloudvolume(arr, cloudpath, info, **kwargs):
    """Write dask array to a cloudvolume."""
    vol = cloudvolume.CloudVolume(cloudpath, info=info, progress=False, **kwargs)
    vol.commit_info()  # pylint: disable=no-member
    return arr.map_blocks(write_chunk_to_cloudvolume, cloudpath, dtype=arr.dtype, **kwargs)


def write_chunk_to_cloudvolume(chunk, cloudpath, block_info, **kwargs):
    """Write a chunk to cloudvolume. This chunk is part of a larger array, but written piecewise in parallel."""
    vol = cloudvolume.CloudVolume(cloudpath, progress=False, parallel=1, **kwargs)

    location = block_info[0]['array-location']
    slices = [slice(s, e) for s, e in location]
    vol[slices] = chunk  # pylint: disable=unsupported-assignment-operation

    return np.zeros([2] * len(chunk.shape))


def to_cloudvolume_downsample(arr, cloudpath, info, offset=(0, 0, 0), **kwargs):
    """Write dask array to a cloudvolume."""
    vol = cloudvolume.CloudVolume(cloudpath, info=info, progress=False, **kwargs)
    vol.commit_info()  # pylint: disable=no-member
    return arr.map_blocks(write_chunk_to_cloudvolume_downsample,
                          cloudpath=cloudpath,
                          offset=offset,
                          dtype=arr.dtype,
                          **kwargs)


def write_chunk_to_cloudvolume_downsample(chunk, cloudpath, offset, block_info, **kwargs):
    """Write a chunk to cloudvolume. This chunk is part of a larger array, but written piecewise in parallel."""
    vol = cloudvolume.CloudVolume(cloudpath, progress=False, parallel=1, **kwargs)
    max_mip = len(vol.info['scales']) - 1  # pylint: disable=no-member

    location = block_info[0]['array-location']
    slices = tuple(slice(s + offset[i], e + offset[i]) if i < 3 else slice(s, e) for i, (s, e) in enumerate(location))
    vol[slices] = chunk  # pylint: disable=unsupported-assignment-operation

    if max_mip > 0:
        factor = (2, 2, 1, 1)[:len(chunk.shape)]
        downsamples = tinybrain.downsample_with_averaging(chunk, factor, num_mips=max_mip)

        for mip, downsample in enumerate(downsamples, 1):  # Counts starting from 1
            vol = cloudvolume.CloudVolume(cloudpath, progress=False, parallel=1, mip=mip, **kwargs)
            slices = tuple(
                slice(s.start // 2, s.stop // 2) if i < 2 else slice(s.start, s.stop) for i, s in enumerate(slices))
            vol[slices] = downsample  # pylint: disable=unsupported-assignment-operation

    return np.zeros([1] * len(chunk.shape))
