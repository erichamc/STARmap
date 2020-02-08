#!/bin/bash
#
# Runs Terastitcher binaries to solve the stitching of IMS images, provided the XML output of the microscope.
#
# The file line of output is the filename of the solution XML file.

set -e  # Exit script whenever any command inside the script fails.
set -x  # Output the command being run

usage() { echo "Usage: $0 [xml_file] [align_params] [merge_channel]"; exit 1; }
[ $# == 3 ] || usage
xml="${1}"
align_params="${2}"
merge_channel="${3}"

# Output files for the various stages of the stitching pipeline.
xml_import="${xml%.xml}_import.xml"
xml_displcompute="${xml%.xml}_displcompute.xml"
xml_displproj="${xml%.xml}_displproj.xml"
xml_displthres="${xml%.xml}_displthres.xml"
xml_placetiles="${xml%.xml}_placetiles.xml"

echo "Step 1: import a volume into TeraStitcher and prepare it for processing."
terastitcher \
    --import \
    --noprogressbar \
    --projin="${xml}" \
    --projout="${xml_import}" \
    --imin_channel="${merge_channel}" \
    --imin_plugin=IMS_HDF5 \
    --imout_depth=16 \
    --volin_plugin="TiledXY|3Dseries"

echo "Step 2: compute pairwise stacks displacements."
# --algorithm can be MIPNCC or PC
USECUDA_X_NCC=1 terastitcher \
    --displcompute \
    --noprogressbar \
    --projin="${xml_import}" \
    --projout="${xml_displcompute}" \
    --imin_channel="${merge_channel}" \
    --imin_plugin=IMS_HDF5 \
    --volin_plugin="TiledXY|3Dseries" \
    --algorithm=MIPNCC \
    ${align_params}

echo "Step 3: project existing displacements along Z axis for each stack by selecting the most reliable one."
terastitcher \
    --displproj \
    --noprogressbar \
    --projin="${xml_displcompute}" \
    --projout="${xml_displproj}"

echo "Step 4: threshold displacements using the given reliability threshold."
terastitcher \
    --displthres \
    --noprogressbar \
    --projin="${xml_displproj}" \
    --projout="${xml_displthres}" \
    --threshold=0.6

echo "Step 5: places tiles in the image space using a globally optimal tiles placement algorithm."
# --algorithm can be MST SCANV SCANH
terastitcher \
    --placetiles \
    --noprogressbar \
    --projin="${xml_displthres}" \
    --projout="${xml_placetiles}"

echo "${xml_placetiles}"