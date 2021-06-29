// 20x, NA=0.75, 2x2 binning
directory = getArgument()
size_xy = 96
size_z = 32

wavelengths = newArray(775, 525, 665, 445, 617);
index=1.365
numerical=0.75
pixel_xy=600
pixel_z=1000

for (i = 0; i < wavelengths.length; i++) {
    w = wavelengths[i];
    print("Working on wavelength " + w);
    run("Diffraction PSF 3D", "index=" + index + " numerical=" + numerical + " wavelength=" + w + " longitudinal=0 image=" + pixel_xy + " slice=" + pixel_z + " width,=" + size_xy +  " height,=" + size_xy + " depth,=" + size_z + " normalization=[Sum of pixel values = 1] title=PSF Wavelength " + w + " nm " + " - " + size_z + "-" + size_xy);
    saveAs("Tiff", directory + "/PSF-Channel-" + i + "-" + w + "nm.tiff");
}
