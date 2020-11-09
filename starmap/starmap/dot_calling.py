"""Module for calling dots using an analysis dataframe."""

import struct

from starmap import io


def call(df_signal, barcode2gene):
    df_signal['signal_pct'] = df_signal.groupby(['round', 'channel'])['signal'].rank(pct=True)

    df_reset = df_signal.reset_index()
    df_maxes = df_reset.groupby(['feature', 'round'])['signal_pct'].idxmax()
    df_maxes = df_reset.loc[df_maxes]

    def mkbarcode(x):
        x = x.sort_values(['round'])
        chns = [str(v) for v in x['channel']]
        return ''.join(chns)

    df_barcodes = df_maxes.groupby(['feature']).apply(mkbarcode).to_frame(name='barcode')
    df_barcodes['gene'] = df_barcodes['barcode'].map(barcode2gene)


def create_annotations(df_coords, dirname):
    """Create annotations for neuroglancer."""
    resolution_xyz = df_coords.attrs['resolution'][::-1]
    shape_xyz = df_coords.attrs['shape'][::-1]

    res_str = '_'.join(str(r) for r in resolution_xyz)
    res_dir = io.join(dirname, res_str)
    io.makedirs(dirname, exist_ok=True)

    with io.fopen(io.join(dirname, 'info'), mode='w') as info_file:
        info = annotation_info(shape_xyz, resolution_xyz)
        info_file.write(info)

    with io.fopen(io.join(res_dir, '0_0_0'), mode='w') as data_file:
        write_coords(df_coords, data_file)


# https://github.com/google/neuroglancer/issues/227#issuecomment-651919531
def write_coords(df_coords, outfile):
    total_count = df_coords.shape[0]

    coords_xyz = df_coords[['x', 'y', 'z']].to_numpy()

    buffer = struct.pack('<Q', total_count)
    for (xcoord, ycoord, zcoord) in coords_xyz:
        pt_buffer = struct.pack('<3f', xcoord, ycoord, zcoord)
        buffer += pt_buffer

    # write the ids at the end of the buffer as increasing integers
    ids = df_coords.index.to_list()
    id_buf = struct.pack('<%sQ' % total_count, *ids)
    buffer += id_buf
    outfile.write(buffer)


# https://github.com/google/neuroglancer/issues/227#issuecomment-651316216
def annotation_info(shape, resolution):
    return f"""
        "@type" : "neuroglancer_annotations_v1",
        "annotation_type" : "POINT",
        "by_id" : {
            "key" : "by_id"
        },
        "dimensions" : {
            "x" : [ {resolution[2]}, "nm" ],
            "y" : [ {resolution[1]}, "nm" ],
            "z" : [ {resolution[0]}, "nm" ]
        },
        "lower_bound" : [ 0, 0, 0 ],
        "properties" : [],
        "relationships" : [],
        "spatial" : [
            {
                "chunk_size" : [ {shape[2]}, {shape[1]}, {shape[0]} ],
                "grid_shape" : [ 1, 1, 1 ],
                "key" : "spatial0",
                "limit" : 10000
            }
        ],
        "upper_bound" : [ {shape[2]}, {shape[1]}, {shape[0]} ]
    """
