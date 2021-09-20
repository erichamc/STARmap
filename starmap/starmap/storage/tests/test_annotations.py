import numpy as np

from starmap.storage import annotations


def test_write_point_annotations(tmp_path):
    ids = [0, 1, 2]
    coords_xyz = np.array(
        [
            [5, 6, 9],
            [2, 2, 2],
            [8, 3, 1],
        ]
    )
    resolution_xyz = [100, 100, 236]
    shape_xyz = (300, 300, 63)
    annotations.write_point_annotations(
        ids, coords_xyz, resolution_xyz, shape_xyz, str(tmp_path)
    )
