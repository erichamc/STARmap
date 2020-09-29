# Synthetic PSF Generation

The files in this directory are macros for Fiji's PSF creator. The output will be a series of tif files that can then be
used for deconvolution.

Example usage:

```
fiji --headless -macro thick.ijm
```

This creates the files:

```
PSF-Wavelength-445-nm-32-96.tif
PSF-Wavelength-525-nm-32-96.tif
PSF-Wavelength-617-nm-32-96.tif
PSF-Wavelength-665-nm-32-96.tif
PSF-Wavelength-775-nm-32-96.tif
```
