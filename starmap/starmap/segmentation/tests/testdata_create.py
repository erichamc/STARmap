# Script showing how the segmentation testdata was acquired

import h5py
import tifffile

path = "/media/ssd/data/raw/20200910OFC2s2/20200910OFC2s2_round11_2020-12-04_08.40.03_F07.ims"

slices = (slice(90, 170), slice(400, 624), slice(400, 624))
with h5py.File(path, "r") as hf:
    nucleus = hf["DataSet/ResolutionLevel 0/TimePoint 0/Channel 3/Data"][slices]
    cell = hf["DataSet/ResolutionLevel 0/TimePoint 0/Channel 2/Data"][slices]

tifffile.imwrite(
    "testdata/segment_cell_80x224x224_input_dapi.tiff",
    nucleus,
    compression=("DEFLATE", 9),
)
tifffile.imwrite(
    "testdata/segment_cell_80x224x224_input_rna.tiff",
    cell,
    compression=("DEFLATE", 9),
)
