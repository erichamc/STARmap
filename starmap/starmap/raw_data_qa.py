"""Methods for creating initial QA data."""

import numpy as np

from starmap.storage import raw_data


def middle_fov_downsample_maxz(prefix, rnd, coords):
    """Calculate downsampled, max-z projection of  the center FOV of an acquisition."""
    # Use the FOV in the middle of the acquisition
    layout = raw_data.extract_layout(prefix)
    layout = np.array(layout)
    fov_num = layout[tuple(s // 2 for s in layout.shape)]

    arr = raw_data.read_fov(prefix, rnd, coords, fov_num)
    arr = arr.squeeze("round")

    # Downsample to 512x512 in yx, the max-project in z
    windows = {dim: arr.sizes[dim] // 512 for dim in ["y", "x"]}
    arr = arr.coarsen(
        windows, boundary="trim", keep_attrs=True
    ).mean()  # pylint: disable=no-member
    arr = arr.max("z")

    return fov_num, arr
