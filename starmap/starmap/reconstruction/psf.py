"""Utilties for creating psfs for deconvolution."""
import os
import subprocess
import tempfile

import numpy as np
import tifffile


class PsfError(Exception):
    """Error occurred during PSF computation."""


def create_theoretical_psf(
    method, wavelengths_nm, index, na, diameter_um, resolution_nm
):
    if method is None or method == "":
        return None

    if method != "fiji":
        raise PsfError("Unknown theoretical PSF model: %s" % method)

    if len(resolution_nm) != 3:
        raise PsfError("Resolution must have length 3: %s" % str(resolution_nm))

    resolution_nm = np.asarray(resolution_nm)
    diameter_um = np.asarray(diameter_um)
    diameter = tuple(np.ceil(f) for f in 1000 * diameter_um / resolution_nm)

    params = {
        "wavelengths_nm": ",".join(str(w) for w in wavelengths_nm),
        "index": index,
        "na": na,
        "pixel_z_nm": resolution_nm[0],
        "pixel_xy_nm": resolution_nm[1],
        "size_z": diameter[0],
        "size_xy": diameter[1],
    }
    macro = FIJI_TEMPLATE % params

    with tempfile.TemporaryDirectory() as tempdir:
        macro_path = os.path.join(tempdir, "config.ijm")
        with open(macro_path, "w") as macro_f:
            macro_f.write(macro)

        subprocess.run(
            ["fiji", "--headless", "-macro", macro_path, tempdir],
            check=True,
        )

        data = []
        for channel in range(len(wavelengths_nm)):
            tiff_path = os.path.join(tempdir, f"channel{channel}.tiff")
            psf = tifffile.imread(tiff_path)
            data.append(psf)

    return np.stack(data)


# flake8: noqa
FIJI_TEMPLATE = """
directory = getArgument()
size_xy = %(size_xy)d
size_z = %(size_z)d

wavelengths_nm = newArray(%(wavelengths_nm)s);
index=%(index)f
numerical=%(na)f
pixel_xy_nm=%(pixel_xy_nm)d
pixel_z_nm=%(pixel_z_nm)d

for (i = 0; i < wavelengths_nm.length; i++) {
    w = wavelengths_nm[i];
    print("Working on wavelength " + w);
    run("Diffraction PSF 3D", "index=" + index + " numerical=" + numerical + " wavelength=" + w + " longitudinal=0 image=" + pixel_xy_nm + " slice=" + pixel_z_nm + " width,=" + size_xy +  " height,=" + size_xy + " depth,=" + size_z + " normalization=[Sum of pixel values = 1] title=PSF Wavelength " + w + " nm " + " - " + size_z + "-" + size_xy);
    saveAs("Tiff", directory + "/channel" + i + ".tiff");
}
"""
