"""Methods to aid in creating precomputed annotations for neuroglancer."""

import struct

from starmap.utils import io_lib, os_lib

KEY = "spatial0"


def write_point_annotations(ids, coords_xyz, resolution_xyz, shape_xyz, dirname):
    """Create point annotation files for neuroglancer."""

    res_dir = os_lib.join(dirname, KEY)
    os_lib.makedirs(res_dir, exist_ok=True)

    info = annotation_info(shape_xyz, resolution_xyz)
    io_lib.write_json(os_lib.join(dirname, "info"), info)

    buffer = precomputed_coords(ids, coords_xyz)
    io_lib.write_binary(os_lib.join(res_dir, "0_0_0"), buffer)


# https://github.com/google/neuroglancer/issues/227#issuecomment-651919531
def precomputed_coords(ids, coords_xyz):
    total_count = coords_xyz.shape[0]

    buffer = struct.pack("<Q", total_count)
    for (xcoord, ycoord, zcoord) in coords_xyz:
        pt_buffer = struct.pack("<3f", xcoord, ycoord, zcoord)
        buffer += pt_buffer

    # write the ids at the end of the buffer as increasing integers
    id_buf = struct.pack("<%sQ" % total_count, *ids)
    buffer += id_buf
    return buffer


# https://github.com/google/neuroglancer/issues/227#issuecomment-651316216
def annotation_info(shape_xyz, resolution_xyz):
    shape_xy = list(shape_xyz)
    dimensions = {dim: [r, "nm"] for dim, r in zip(["x", "y", "z"], resolution_xyz)}
    return {
        "@type": "neuroglancer_annotations_v1",
        "annotation_type": "POINT",
        "by_id": {"key": "by_id"},
        "dimensions": dimensions,
        "lower_bound": [0, 0, 0],
        "properties": [],
        "relationships": [],
        "spatial": [
            {
                "chunk_size": shape_xy,
                "grid_shape": [1, 1, 1],
                "key": KEY,
                "limit": 100_000,
            }
        ],
        "upper_bound": shape_xy,
    }
