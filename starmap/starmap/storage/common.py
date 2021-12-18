import collections

ImagingMetadata = collections.namedtuple(
    "ImagingMetadata",
    [
        "layout",
        "resolution",
        "shape",
        "num_channels",
        "dtype",
        "fov_len",
        "stitch_params",
        "displacement",
        "objective_magnification",
        "index_of_refraction",
        "numerical_aperture",
        "wavelengths_nm",
    ],
)
