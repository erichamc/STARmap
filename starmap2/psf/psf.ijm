wavelengths = newArray(405, 775, 617, 665, 521);
size_xy = 32
size_z = 16
for (i = 0; i < wavelengths.length; i++) {
    w = wavelengths[i];
    print("Working on wavelength " + w);
    run("Diffraction PSF 3D", "index=1.365 numerical=1.20 wavelength=" + w + " longitudinal=0 image=100.50 slice=234.30 width,=" + size_xy +  " height,=" + size_xy + " depth,=" + size_z + " normalization=[Sum of pixel values = 1] title=PSF Wavelength " + w + " nm " + " - " + size_z + "-" + size_xy);
    saveAs("Tiff", "PSF-Wavelength-" + w + "-nm-" + size_z + "-" + size_xy + ".tif");
}
