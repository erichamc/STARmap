"""Starmap processing methods."""

import json
import os
import re
import shutil
from xml.etree import ElementTree

import dask.array as da
import h5py
import numpy as np
from skimage import transform
import zarr


class DataReadError(Exception):
    """Error during StarMap Data Read."""


def read_raw(dataset_dir, dataset, num_channels, rounds, chunks, fovs=None):
    """Open incoming data as dask array."""

    # Take layout from round 0
    rnd_0_xml = open(f'/media/ssd/data/raw/{dataset_dir}/{rounds[0]}_{dataset}.xml').read()
    layout = np.flip(extract_layout(rnd_0_xml))

    # Take image info from round0, fov0
    fov_00_file = h5py.File(f'/media/ssd/data/raw/{dataset_dir}/{rounds[0]}_{dataset}_F00.ims', 'r')
    img_md = fov_00_file['DataSetInfo/Image']

    zmax = int(img_md.attrs['Z'].tostring())
    ymax = int(img_md.attrs['Y'].tostring())
    xmax = int(img_md.attrs['X'].tostring())

    voxel_size_nm = np.zeros(3, np.int)
    for dim_index, dim_name in enumerate(['X', 'Y', 'Z']):
        ext_max = float(img_md.attrs['ExtMax%d' % dim_index].tostring())
        ext_min = float(img_md.attrs['ExtMin%d' % dim_index].tostring())
        extent = ext_max - ext_min
        pixels = int(img_md.attrs[dim_name].tostring())
        voxel_size_nm[dim_index] = 1000 * extent / pixels

    data_rnds = []
    for round_name in rounds:
        data_rows = []
        for row in range(layout.shape[0]):
            data_cols = []
            for col in range(layout.shape[1]):
                fov = layout[row][col]
                if fovs and fov not in fovs:
                    continue
                fov_file = h5py.File(f'/media/ssd/data/raw/{dataset_dir}/{round_name}_{dataset}_F{fov:02}.ims', 'r')
                timepoint = fov_file[f'DataSet/ResolutionLevel 0/TimePoint 0']
                data_chns = []
                for chn in range(num_channels):
                    data_chn = da.from_array(timepoint[f'Channel {chn}/Data'], chunks=chunks)
                    data_chn = data_chn[:zmax, :ymax, :xmax]
                    data_chns.append(data_chn)
                data_fov = da.stack(data_chns)  # Channels are stacked into new dimension
                data_cols.append(data_fov)
            if data_cols:
                data_row = da.concatenate(data_cols, axis=3)  # 3=x in czyx
                data_rows.append(data_row)
        if data_rows:
            data_rnd = da.concatenate(data_rows, axis=2)  # 2=y in czyx
            data_rnds.append(data_rnd)
    if not data_rnds:
        raise DataReadError('No data requested')
    data = da.stack(data_rnds)  # Rounds are stacked into new dimension
    print('Data has shape', data.shape)
    print('Data has chunksize', data.chunksize)
    return data, voxel_size_nm


def extract_layout(terastitcher_xml, output_data=False):
    """Return the layout of the fields as a 2d numpy matrix"""
    root = ElementTree.fromstring(terastitcher_xml)
    dims = root.find('dimensions')
    ncols = int(dims.attrib['stack_columns'])
    nrows = int(dims.attrib['stack_rows'])
    nslices = int(dims.attrib['stack_slices'])
    assert nslices == -1

    if output_data:
        matrix = np.full((nrows, ncols), None, dtype=object)
    else:
        matrix = np.full((nrows, ncols), -1, dtype=np.int)

    stacks = root.find('STACKS')
    for stack in stacks:
        img = stack.attrib['IMG_REGEX']
        field_search = re.search(r'_F(?P<field>\d+)\.ims$', img)
        col = int(stack.attrib['COL'])
        row = int(stack.attrib['ROW'])
        if output_data:
            abs_h = int(stack.attrib['ABS_H'])
            abs_v = int(stack.attrib['ABS_V'])
            data = {
                'filename': img,
                'x_offset': abs_h,
                'y_offset': abs_v,
            }
            matrix[row, col] = data
        else:
            field = int(field_search.group('field'))
            matrix[row, col] = field
    return matrix


def stitch_20191009OFC2sec2A1_quadrant(image):
    stitched_rest = da.block([[image[1:, :, :, :2020, :2017], image[1:, :, :, :2020, 2048:]],
                              [image[1:, :, :, 2048:, :2017], image[1:, :, :, 2048:, 2048:]]])

    # TODO: Instead of creating array in memory, concatenate
    stitched_0 = np.zeros((1, ) + stitched_rest[0].shape, image.dtype)
    stitched_0[:, :, :, :2048 - 231, 75:2048 + 75] = image[0, :, :, 231:2048, :2048]
    stitched_0[:, :, :, 2048 - 103:4096 - 103, 75:2048 + 75] = image[0, :, :, 2048:4096, :2048]
    stitched_0[:, :, :, :2048 - 231, 2048 + 200:4065] = image[0, :, :, 231:2048, 2048:4096 - 231]
    stitched_0[:, :, :, 2048 - 103:4096 - 103, 2048 + 200:4065] = image[0, :, :, 2048:4096, 2048:4096 - 231]

    stitched_0_arr = da.from_array(stitched_0, chunks=(1, ) + stitched_rest.chunks[1:])

    return da.concatenate([stitched_0_arr, stitched_rest], axis=0)


def store(arr, path, xy_downsamples=0, **kwargs):
    """Store dask array in zarr n5 format.  Overwrites data already at `path`."""

    if arr.ndim < 2:
        raise ValueError('Require ndim >= 2')

    try:
        shutil.rmtree(path)
    except FileNotFoundError:
        pass
    os.makedirs(path)

    # Create top-level metadata.  Similar to BigData, but does not use setup or timepoint
    # directories.  Untested if BigDataViewer will be able to read this format.  See:
    # https://github.com/bigdataviewer/bigdataviewer-core/blob/master/BDV%20N5%20format.md
    # NOTE: This is in xyzc format, even though the rest of the code is in czyx.  I learned
    # this by looking at the attributes.json created by the Zarr N5Store library in the
    # ``to_zarr`` call below.
    factors = [(2**i, 2**i) + (1, ) * (len(arr.shape) - 2) for i in range(xy_downsamples + 1)]

    attributes = {'downsamplingFactors': factors, 'dataType': arr.dtype.name}
    with open(os.path.join(path, 'attributes.json'), 'w') as attr_file:
        json.dump(attributes, attr_file, indent=4)

    def downscale2(chunk):
        factor = (1, ) * (len(chunk.shape) - 2) + (2, 2)
        return transform.downscale_local_mean(chunk, factor)

    tasks = []
    for downsample in range(xy_downsamples + 1):
        store_path = os.path.join(path, f's{downsample}')
        n5_store = zarr.N5Store(store_path)
        if downsample > 0:
            chunksize = arr.chunksize
            chunks = chunksize[:-2] + (chunksize[-2] // 2, chunksize[-1] // 2)
            arr = arr.map_blocks(downscale2, chunks=chunks, dtype=arr.dtype)
            # Rechunk back to original chunksize
            arr = arr.rechunk(chunksize)
        task = arr.to_zarr(n5_store, compute=False, compression='gzip', overwrite=True, **kwargs)
        tasks.append(task)
    return tasks
