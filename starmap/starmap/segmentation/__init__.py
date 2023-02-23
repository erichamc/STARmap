from .convex_hull import find_hulls  # noqa
from .dilation import segment_dilation  # noqa
from .segmentation import segment, segment_cell, segment_nucleus, label_fovs, copy_morph, hull_fovs, center_of_mass_fovs  # noqa


def convert_segmentation_params(resolution_nm, diameter_um, filter_sigma_nm=None):
    """Converts the segmentation parameters to pixels, based on the 3d voxel resolution.

    Parameters may be either length 1 or length 3.
    """
    import numpy as np

    assert len(resolution_nm) == 3, "Resolution must have length 3"
    resolution_nm = np.asarray(resolution_nm)

    diameter_px = tuple(int(np.ceil(d)) for d in 1000 * diameter_um / resolution_nm)

    filter_sigma_px = None
    if filter_sigma_nm is not None:
        filter_sigma_px = tuple(
            int(np.ceil(s)) for s in filter_sigma_nm / resolution_nm
        )

    return diameter_px, filter_sigma_px
