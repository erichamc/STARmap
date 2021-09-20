"""Methods for creating initial QA data."""
import numpy as np
from skimage import transform

from starmap.utils import io_lib, os_lib


def downsampled(path, prefix):
    """Calculate downsampled, max-z projection of FOV of an acquisition."""
    result = []
    channel_paths = os_lib.glob(os_lib.join(path, "CH_*"))
    for channel_path in channel_paths:
        fov_paths = sorted(os_lib.glob(os_lib.join(channel_path, "*.tif")))
        fov_path = fov_paths[len(fov_paths) // 2]

        image = io_lib.read_tiff(fov_path)
        image = image.max(0)
        factors = tuple(int(np.ceil(s / 512)) for s in image.shape)
        image = transform.downscale_local_mean(image, factors)

        result.append(
            {
                f"{prefix}_channel": os_lib.basename(channel_path),
                f"{prefix}_num": os_lib.basename(fov_path),
                f"{prefix}_image": image,
            }
        )

    return result
