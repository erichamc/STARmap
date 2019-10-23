#!/bin/bash
#
# Runs Terastitcher binaries to stitch together IMS images, provided the XML output of the microscope.
#
# NOTE: The original XML file has its layout flipped in both x- and y-directions, as compared to what
# terastitcher is expecting.  The flip_xml.py script is used to create a new, corrected XML file prior
# to stitching.

set -e  # Exit script whenever any command inside the script fails.
set -x  # Output the command being run

usage() { echo "Usage: $0 [xml_file]"; exit 1; }
[ $# == 1 ] || usage
xml_file="${1}"
xml_orig=$(basename "${xml_file}")

# XML files used or created by the Terastitcher binaries.
xml="${xml_orig%.xml}_flip.xml"
xml_intermediate="${xml%.xml}_FirstStep.xml"
xml_final="${xml%.xml}_Out.xml"

# Metadata from an image is necessary for the final step.
metadata_img="${xml_orig%.xml}_F00.ims"

# Final output image
stitched_img="${xml_orig%.xml}_StitchedImage.ims"

# Terastitcher binaries must be run from the directory containing the data.
cd $(dirname ${xml_file})

# Creates an updated XML file.
script_dir="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
python3 "${script_dir}/flip_xml.py" --input "${xml_orig}" --output="${xml}"

# Terastitcher step 1: Import and prepare the volume.
terastitcher \
    --noprogressbar \
    -1 \
    --projin="${xml}" \
    --projout="${xml_intermediate}" \
    --imin_channel=0 \
    --imin_plugin=IMS_HDF5 \
    --volin_plugin="TiledXY|3Dseries" \
    --imout_depth=16

# Terastitcher steps 2-5: Determine the tile displacments and calculate the optimal tile placement.
terastitcher \
    -2 -3 -4 -5 \
    --noprogressbar \
    --projin="${xml_intermediate}" \
    --projout="${xml_final}" \
    --imin_channel=0 \
    --imin_plugin=IMS_HDF5 \
    --volin_plugin="TiledXY|3Dseries" \
    --threshold=0.6 \
    --sH=24 \
    --sV=24 \
    --sD=1

# NOTE: Step 6 of a Terastitcher pipeline, which handles multi-resolution tiles, is skipped because
# our data is single-resolution.

# Teraconverter writes out the fully stitched image.
teraconverter \
    --noprogressbar \
    --imin_plugin=IMS_HDF5 \
    -s="${xml_final}" \
    -d="${stitched_img}" \
    --sfmt="TIFF (unstitched, 3D)" \
    --dfmt="HDF5 (Imaris IMS)" \
    --mdata_fname="${metadata_img}"

# If there was an error in the above commands, they do not exit with error codes.  The best change
# to find an error is to notice that the stitched image was not created.
if [ ! -f "${stitched_img}" ]; then
    exit -1
fi

# Provide the name of the stitched image to downstream processing scripts.
echo $(realpath "${stitched_img}")
