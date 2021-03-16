# Synthetic PSF Generation

The files in this directory are macros for Fiji's PSF creator. The output will be a series of tif files that can then be
used for deconvolution.pyt

Example usage (needs both Fiji and gsutil to be installed):

```bash
python generate_psf.py --macro config6.ijm
```

This creates a zarr array of the PSF in each channel at `gs://starmap-prod/data/psf/config6.ijm`.
