"""Generate PSF images for StarMap deconvolution.

Requires Fiji <= 1.51, as later versions do not work in headless with these macros.
"""
import argparse
import glob
import os
import subprocess
import tempfile

import dask.array as da
import tifffile

parser = argparse.ArgumentParser()
parser.add_argument("--fiji_path", default="fiji")
parser.add_argument("--gcs_path", default="gs://starmap-prod/data/psf")
parser.add_argument("--macro", required=True)
args = parser.parse_args()


file_path = os.path.dirname(os.path.realpath(__file__))
macro_path = os.path.join(file_path, "macros", args.macro)

with tempfile.TemporaryDirectory() as tiff_dir, tempfile.TemporaryDirectory() as zarr_dir:
    subprocess.run(
        [args.fiji_path, "--headless", "-macro", macro_path, tiff_dir],
        check=True,
    )

    data = []
    num_channels = len(os.listdir(tiff_dir))
    for channel in range(num_channels):
        psf_tiff = glob.glob(os.path.join(tiff_dir, f"PSF-Channel-{channel}-*nm.tiff"))
        if len(psf_tiff) != 1:
            raise ValueError("Bad channel %d" % channel)
        psf = tifffile.imread(psf_tiff[0])
        data.append(psf)

    da.stack(data).to_zarr(zarr_dir)
    print("Writing to cloud")
    subprocess.run(
        ["gsutil", "-mq", "cp", "-r", str(zarr_dir), f"{args.gcs_path}/{args.macro}"]
    )
