from starmap.utils import utils_lib

from .preprocess_tiff import preprocess_tiff_stack  # noqa
from .preprocess_tiff import align_and_filter # noqa
from .psf import create_theoretical_psf  # noqa


def convert_preprocess_params(
    resolution_nm, tophat_diameter_nm, tophat_filter_sigma_nm
):
    """Converts the preprocess parameters to pixels, based on the 3d voxel resolution.

    Parameters may be either length 1 or length 3.
    """
    import numpy as np

    assert len(resolution_nm) == 3, "Resolution must have length 3"
    resolution_nm = np.asarray(resolution_nm)

    tophat_selem = None
    tophat_filter_sigma = None

    if tophat_diameter_nm:
        tophat_radius_px = tuple(
            np.ceil(f) for f in tophat_diameter_nm / resolution_nm / 2
        )
        tophat_selem = utils_lib.ellipsoid(*tophat_radius_px)

    if tophat_filter_sigma_nm:
        tophat_filter_sigma = tuple(
            np.ceil(f) for f in tophat_filter_sigma_nm / resolution_nm
        )

    return tophat_selem, tophat_filter_sigma
