"""Generate PSF images for StarMap deconvolution.

Requires Fiji <= 1.51, as later versions do not work in headless with these macros.
"""
import argparse
import re
import subprocess
from pathlib import Path
import tempfile

import dask.array as da
import tifffile

parser = argparse.ArgumentParser()
parser.add_argument("--fiji_path", default="fiji")
parser.add_argument("--gcs_path", default="gs://starmap-prod/data/psf")
parser.add_argument("--macro", required=True)
args = parser.parse_args()

subprocess.run([args.fiji_path, "--headless", "-macro", args.macro], check=True)

data = []
for psf_tiff in sorted(Path(".").glob("PSF-Channel-*-*nm.tiff")):
    match = re.match(
        r"PSF-Channel-(?P<channel>\d+)-(?P<wavelength>\d+)nm.tiff", str(psf_tiff)
    )
    channel, wavelength = map(int, match.groups(["channel", "wavelength"]))

    psf = tifffile.imread(psf_tiff)
    data.append(psf)
    psf_tiff.unlink()

data = da.stack(data)

with tempfile.TemporaryDirectory() as dirname:
    data.to_zarr(dirname)
    subprocess.run(
        ["gsutil", "-mq", "cp", "-r", dirname, f"{args.gcs_path}/{args.macro}"]
    )
