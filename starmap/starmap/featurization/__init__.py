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
    
    tasks = []
    for fov in fovs:
        tasks.append(
            dask.delayed(_detect_combinatorial_fov)(
                fov,
                fov_len,
                fov_coords_paths[fov],
                combinatorial_ref_path,
                comb_channels,
                shape,
                diameter,
                separation,
                minmass,
                depth,
                priority_bounds_map[fov]
            )
        )
    return tasks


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
    priority_bounds
):
    from starmap.utils import io_lib
    from starmap.utils import os_lib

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
    from starmap import storage
    storage.write_df(ddf_coords, fov_coords_path).compute(scheduler='processes')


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
    for fov in fovs:
        tasks.append(
            dask.delayed(_measure_dots_fov)(
                fov,
                fov_len,
                fov_coords_paths[fov],
                fov_signal_paths[fov],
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
    from starmap.utils import io_lib
    from starmap.utils import os_lib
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
    storage.write_df(signal, fov_signal_path).compute(scheduler='processes')


def decode_amplicons(
    fovs,
    fov_signal_paths,
    fov_genes_paths,
    barcode_map
):
    tasks = []
    for fov in fovs:
        tasks.append(
            dask.delayed(_decode_fov)(
                fov_signal_paths[fov],
                fov_genes_paths[fov],
                barcode_map
            )
        )
    return tasks

def _decode_fov(
    fov_signal_path,
    fov_genes_path,
    barcode_map
):
    from starmap import storage
    from . import decode
    
    fov_signal = storage.read_df(fov_signal_path)
    fov_signal['feature'] = fov_signal.index
    unique_indices = np.sort(np.unique(fov_signal.index.values))
    barcode_array, gene_list, codes = decode.barcode_map_to_array(barcode_map)
    spot_values = decode.pivot_table_3d(fov_signal, 'feature', 'channel', 'round', 'signal')
    rev_ix_map = dict(zip(np.arange(len(unique_indices)), unique_indices))
    out = decode.decoding_function(spot_values, barcode_array)

    for j,r in enumerate(codes):
        codes[j] = ''.join(np.array(r).astype('str'))
    df_class_names = np.concatenate((np.array(gene_list),['infeasible','background','nan']))
    df_class_codes = np.concatenate((codes,['inf','0000','NA']))
    decoded_spots_df = decode.decoding_output_to_dataframe(out, df_class_names, codes)
    decoded_spots_df.index = decoded_spots_df.index.map(rev_ix_map)
    
    storage.write_df(dd.from_pandas(decoded_spots_df, npartitions=1), fov_genes_path).compute()