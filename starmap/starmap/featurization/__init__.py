"""Package for detecting and decoding barcoded dots."""

import dask.dataframe as dd
import dask
import dask.array as da
import numpy as np

from .normalization import normalize  # noqa




def featurize(
    image,
    diameter,
    minmass,
    separation,
    crop,
    detect_first_round_only=False,
    overlap=True,
):
    """Run dot detection and measurement on a 5-d image.

    Parameters
    -----------
    image: dask.Array with dims (round, channel, z, y, x)
        Image intensity.
    diameter: tuple of size 3
        Rough diameter of dots.
    minmass: float
        The `trackpy` parameter for minimum dot intensity.
    separation: tuple of size 3
        Minimum separation between dots
    crop: tuple of size 3
        Length of a cube in which to measure dot intensity.
    detect_first_round_only: bool
        If True, run detection only on initial round.  Otherwise, run detection on all rounds.
        Used for combinatorial data.

    Returns
    -------
    ddf_coords : dask.DataFrame
        Coordinate information about detected dots.
        Columns are z, y, x, mass, round_detected, channel_detected
        Index is feature
    ddf_signal: dask.DataFrame
        Signal measurement for each dot in ddf_array.
        Index matches ddf_array
        Columns are "round", "channel", "signal"
    """
    depth = None
    
    if overlap:
        # Depth must be large enough to accomodate the radial size of the expected
        # dot size, as well as the crop area used for measuring dot intensity.
        depth = np.max([diameter, crop], axis=0) // 2

        # Depth must also be large enough to reject neighboring dots closer than the
        # separation.
        depth = np.max([depth, separation], axis=0)
        depth = depth.astype(np.int64)

    from . import detection, measurement

    chunksizes = image.chunksize
    image = image.rechunk({3: chunksizes[3]*2, 4: chunksizes[4]*2})

    image_detect = image[[0]] if detect_first_round_only else image
    ddf_array = detection.detect_features(
        image_detect, diameter, minmass, separation, depth
    )
    ddf_coords = dd.concat(ddf_array.flatten().tolist())
    ddf_signal = measurement.measure_signal(image, ddf_array, crop, depth=depth)
    return ddf_coords, ddf_signal


def featurize_combinatorial(
    image,
    diameter,
    minmass,
    separation,
    crop,
    barcode_to_gene,
    confidence_threshold,
):
    """Run dot detection, dot measurment, and barcode calling on a 5-d image.

    Parameters
    -----------
    image: dask.Array with dims (round, channel, z, y, x)
        Image intensity.
    diameter: tuple of size 3
        Rough diameter of dots.
    minmass: float
        The `trackpy` parameter for minimum dot intensity.
    separation: tuple of size 3
        Minimum separation between dots
    crop: tuple of size 3
        Length of a cube in which to measure dot intensity.
    barcode_to_gene: dict
        Mapping from an tuple of channels (i.e. (1,3,2,4)) to a gene name.
    confidence_threshold: float
        Minimum confidence value to consider a base call "good".
        See `call` module for details.

    Returns
    -------
    ddf_coords : dask.DataFrame
        Coordinate information about detected dots.
        Columns are z, y, x, mass, round_detected, channel_detected
        Index is feature
    ddf_signal: dask.DataFrame
        Signal measurement for each dot in ddf_array.
        Index matches ddf_array
        Columns are "round", "channel", "signal"
    ddf_gene: dask.DataFrame
        Gene call per feature.
        Index is "feature"
        Columns are "gene", "num_bad_calls"
    ddf_barcode: dask.DataFrame
        Base call per feature-round.
        Index is "feature"
        Columns are "round", "call", "confidence"
    """
    ddf_coords, ddf_signal = featurize(
        image,
        diameter,
        minmass,
        separation,
        crop,
        detect_first_round_only=True,
    )
    #from . import call

    #ddf_gene, ddf_barcode = call.call_gene(
    #    ddf_signal, barcode_to_gene, confidence_threshold
    #)
    return ddf_coords, ddf_signal#, ddf_gene, ddf_barcode



def to_odd_int(x):
    """Returns the smallest odd integer larger than `x`."""
    return int(np.ceil(x) // 2 * 2 + 1)


def convert_featurization_params(resolution_nm, diameter_nm, separation_nm, crop_nm):
    """Converts the featurization parameters to pixels, based on the 3d voxel resolution.

    Parameters may be either length 1 or length 3.
    """
    assert len(resolution_nm) == 3, "Resolution must have length 3"
    resolution_nm = np.asarray(resolution_nm)

    # Default smoothing is 1 pixel and diameter must be an odd integer larger than that.
    diameter_px = tuple(max(3, to_odd_int(d)) for d in diameter_nm / resolution_nm)
    separation_px = tuple(separation_nm / resolution_nm)
    # Crop size must be an odd integer.
    crop_px = tuple(to_odd_int(v) for v in crop_nm / resolution_nm)

    return diameter_px, separation_px, crop_px


def detect_combinatorial(
    fovs,
    fov_len,
    fov_coords_paths,
    combinatorial_ref_path,
    comb_channels,
    shape,
    diameter,
    separation,
    minmass,
    depth,
    priority_bounds_map
):
    
    ddfs = []
    for i, fov in enumerate(fovs):
        ddfs.append(
            dask.delayed(_detect_combinatorial_fov)(
                fov,
                fov_len,
                fov_coords_paths[i],
                combinatorial_ref_path,
                comb_channels,
                shape,
                diameter,
                separation,
                minmass,
                depth,
                priority_bounds_map[fov],
                len(fovs)
            )
        )
    return ddfs


def _detect_combinatorial_fov(
    fov,
    fov_len,
    fov_coords_path,
    combinatorial_ref_path,
    comb_channels,
    shape,
    diameter,
    separation,
    minmass,
    depth,
    priority_bounds,
    n_fov
):
    from starmap.utils import io_lib, os_lib, utils_lib

    data = []
    for ch in comb_channels:
        data.append(
            np.squeeze(
                io_lib.read_tiff(os_lib.join(combinatorial_ref_path, f'CH_{ch}', f'F{fov.zfill(fov_len)}.tif'))
            )
        )
    data = da.from_array([data], chunks=[1, len(comb_channels), shape[0]//2, shape[1]//4, shape[2]//4])
    from . import detection
    ddf_array = detection.detect_features(
        data, diameter, minmass, separation, depth,
    )
    ddf_coords = dd.concat(ddf_array.flatten().tolist())
    # restrict detected amplicons to only ones within the FOV priority bounds
    ddf_coords = ddf_coords[ddf_coords['y'].between(priority_bounds['top'], priority_bounds['bottom']) & ddf_coords['x'].between(priority_bounds['left'], priority_bounds['right'])]
    ddf_coords = ddf_coords.repartition(npartitions=1)
    # change feature index values to be unique per FOV
    shift = int(np.ceil(np.log2(n_fov)))
    # left shift the binary representation of the indices and add the fov number
    (ddf_coords,) = utils_lib.compute(ddf_coords)
    ddf_coords.index = (ddf_coords.index.values << shift) + int(fov)
    ddf_coords.to_parquet(fov_coords_path, engine='pyarrow')
    #from starmap import storage
    #out = storage.write_df(ddf_coords, fov_coords_path, overwrite=True)
    #(ddf_coords, out) = utils_lib.compute(ddf_coords, out, scheduler='processes')
    return ddf_coords


def measure_dots(
    fovs,
    fov_len,
    fov_coords_paths,
    fov_signal_paths,
    comb_round_paths,
    comb_channels,
    shape,
    dtype,
    crop
):
    tasks = []
    for i, fov in enumerate(fovs):
        tasks.append(
            dask.delayed(_measure_dots_fov)(
                fov,
                fov_len,
                fov_coords_paths[i],
                fov_signal_paths[i],
                comb_round_paths,
                comb_channels,
                shape,
                dtype,
                crop
            )
        )
    return tasks

def _measure_dots_fov(
    fov,
    fov_len,
    fov_coords_path,
    fov_signal_path,
    comb_round_paths,
    comb_channels,
    shape,
    dtype,
    crop
):
    from starmap.utils import io_lib, os_lib, utils_lib
    from . import measurement

    data = []
    for round_p in comb_round_paths:
        chan_dat = []
        for ch in comb_channels:
            path = os_lib.join(round_p, f'CH_{ch}', f'F{fov.zfill(fov_len)}.tif')
            chan_dat.append(
                da.squeeze(
                    da.from_delayed(
                        dask.delayed(io_lib.read_tiff)(path), shape=shape, dtype=dtype
                    )
                )
            )
        data.append(da.squeeze(da.stack(chan_dat)))
    data = da.squeeze(da.stack(data,0))

    from starmap import storage
    fov_amplicon_coords = storage.read_df(fov_coords_path)

    signal = measurement.measure_signal_fov(data, fov_amplicon_coords, crop, depth=None)
    (signal,) = utils_lib.compute(signal)
    signal.to_parquet(fov_signal_path, engine='pyarrow')
    return

@dask.delayed
def compute_wrapper(fn):
    from starmap.utils import utils_lib
    with dask.annotate(resources={"GPU":1}):
        return utils_lib.compute(fn, scheduler="synchronous", optimize_graph=False)

def decode_amplicons(
    fovs,
    fov_signal_paths,
    fov_genes_paths,
    barcode_map
):
    tasks = []
    for i, fov in enumerate(fovs):
        tasks.append(
                compute_wrapper(exec_decode(
                    fov_signal_paths[i],
                    fov_genes_paths[i],
                    barcode_map)
                )
            )
    return tasks

@dask.delayed
def exec_decode(
    fov_signal_path,
    fov_genes_path,
    barcode_map
):
    import tempfile
    import pickle
    import subprocess
    from starmap.utils import os_lib
    from starmap.utils import command_lib

    ctx = tempfile.TemporaryDirectory(dir="/tmp")
    with ctx as tmpdir:
        tfile = os_lib.join(tmpdir, "bcmap.pkl")
        with open(tfile, 'wb') as f:
            pickle.dump(barcode_map, f)
        
        command_lib.execute(
            ["python", "/starmap/starmap/featurization/decode_exec.py", fov_signal_path, fov_genes_path, tfile],
        )
        

@dask.delayed
def decode_fov(
    fov_signal_path,
    fov_genes_path,
    barcode_map
):
    from starmap import storage
    from . import decode
    from starmap.utils import utils_lib
    import pandas as pd

    fov_signal = pd.read_parquet(fov_signal_path)
    #(fov_signal,) = utils_lib.compute(fov_signal, scheduler='synchronous')
    fov_signal['feature'] = fov_signal.index
    unique_indices = np.sort(np.unique(fov_signal.index.values))
    barcode_array, gene_list, codes = decode.barcode_map_to_array(barcode_map)
    rev_ix_map = dict(zip(np.arange(len(unique_indices)), unique_indices))
    batch_size = 15000
    if len(fov_signal.index.unique()) >= batch_size:
        try:
            out = decode.decoding_function(fov_signal, barcode_array, batch_size=batch_size)
            for j,r in enumerate(codes):
                codes[j] = ''.join(np.array(r).astype('str'))
            df_class_names = np.concatenate((np.array(gene_list),['infeasible','background','nan']))
            df_class_codes = np.concatenate((codes,['inf','0000','NA']))
            decoded_spots_df = decode.decoding_output_to_dataframe(out, df_class_names, codes)
            decoded_spots_df.index = decoded_spots_df.index.map(rev_ix_map)
        except:
            decoded_spots_df = pd.DataFrame(index=unique_indices, columns=['Name', 'Code', 'Probability'])
    else:
        decoded_spots_df = pd.DataFrame(index=unique_indices, columns=['Name', 'Code', 'Probability'])
    decoded_spots_df.index.name = 'feature'
    decoded_spots_df.to_parquet(fov_genes_path, engine='pyarrow')
    #return out["params"]
    #utils_lib.compute(out)

def feature_join_fovs(
    fovs,
    fov_cyto_seg_paths,
    fov_dot_seg_labels,
    fov_com_paths,
    fov_hulls_paths,
    running_max_n,
    shape,
    local_coords
):
    """Assign amplicons to segments in each FOV.
    Segment assignments are tagged by segment size for downstream deduplication.
    """
    joins = []
    for i, fov in enumerate(fovs):
        joins.append(
            dask.delayed(_feature_join_fov)(
                fov,
                fov_cyto_seg_paths[i],
                fov_dot_seg_labels[i],
                fov_com_paths[i],
                fov_hulls_paths[i],
                running_max_n[i],
                shape,
                local_coords[i]
            )
        )
    return joins

def _feature_join_fov(
    fov,
    fov_cyto_seg_path,
    fov_dot_seg_labels,
    fov_com_path,
    fov_hull_path,
    max_n,
    shape,
    local_features
):
    """
    For each FOV segment labels
        - relabel segments by cumsum of max_n
        - renumber fov_com
        - renumber fov_hulls for later use
        - pull features in global coordinate bounds of FOV, shift to local
        - Assign to segment labels, tag by fov_com count for segment
        - Save all updated dataframes and arrays out
    """
    from starmap import storage
    from starmap.utils import utils_lib

    # renumber segmentation label values to be unique across FOVs
    labels = storage.read_array(fov_cyto_seg_path)
    label_offset = da.where(labels > 0, np.int32(max_n), np.int32(0))
    labels += label_offset
    #lout = storage.write_array(labels, fov_cyto_seg_path, overwrite=True)
    #lout = utils_lib.compute(lout)


    # renumber ddf_com index values to be unique across FOVs
    ddf_com = storage.read_df(fov_com_path)
    ddf_com.index += max_n
    (ddf_com,) = utils_lib.compute(ddf_com)
    #com_write = storage.write_df(ddf_com, fov_com_path, overwrite=True)
    #ddf_com, com_write = utils_lib.compute(ddf_com, com_write)

    from . import feature_segment_join
    # index is dots feature index, column is segment_id
    # rechunk all dimensions to no-chunking
    labels = labels.rechunk(dict(zip(range(len(labels.shape)), len(labels.shape)*[-1])))
    df_join = feature_segment_join.join(storage.read_df(local_features), labels)
    (df_join,) = utils_lib.compute(df_join)
    
    # tag by segment count
    df_join["size"] = np.array(ddf_com.loc[df_join["segment_id"],:]["count"])
    df_join.to_parquet(fov_dot_seg_labels, engine='pyarrow')
    #out = storage.write_df(dd.from_pandas(df_join, 1), fov_dot_seg_labels, overwrite=True)
    #utils_lib.compute(out)

