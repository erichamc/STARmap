#!/bin/bash
#
# Runs Terastitcher binaries to solve the stitching of IMS images, provided the XML output of the microscope.
#
# The file line of output is the filename of the solution XML file.

set -e  # Exit script whenever any command inside the script fails.
set -x  # Output the command being run

usage() { echo "Usage: $0 [xml_file] [align_params]"; exit 1; }
[ $# == 2 ] || usage
xml="${1}"
align_params="${2}"

# Output files for the various stages of the stitching pipeline.
xml_import="${xml%.xml}_import.xml"
xml_displcompute="${xml%.xml}_displcompute.xml"
xml_displproj="${xml%.xml}_displproj.xml"
xml_displthres="${xml%.xml}_displthres.xml"
xml_placetiles="${xml%.xml}_placetiles.xml"

echo "Step 1: import a volume into TeraStitcher and prepare it for processing."
terastitcher \
    --mdata_bin=/dev/null \   # Important! Avoids creation of file which confuses subequent teratools calls.
    --import \
    --noprogressbar \
    --projin="${xml}" \
    --projout="${xml_import}" \
    --imin_plugin=tiff3D \
    --imout_depth=16 \
    --volin_plugin="TiledXY|3Dseries"

echo "Step 2: compute pairwise stacks displacements."
# --algorithm can be MIPNCC or PC
USECUDA_X_NCC=1 terastitcher \
    --mdata_bin=/dev/null \    # Important! Avoids creation of file which confuses subequent teratools calls.
    --displcompute \
    --noprogressbar \
    --projin="${xml_import}" \
    --projout="${xml_displcompute}" \
    --imin_plugin=tiff3D \
    --volin_plugin="TiledXY|3Dseries" \
    --algorithm=MIPNCC \
    ${align_params}

echo "Step 3: project existing displacements along Z axis for each stack by selecting the most reliable one."
terastitcher \
    --mdata_bin=/dev/null \    # Important! Avoids creation of file which confuses subequent teratools calls.
    --displproj \
    --noprogressbar \
    --projin="${xml_displcompute}" \
    --projout="${xml_displproj}"

echo "Step 4: threshold displacements using the given reliability threshold."
terastitcher \
    --mdata_bin=/dev/null \    # Important! Avoids creation of file which confuses subequent teratools calls.
    --displthres \
    --noprogressbar \
    --projin="${xml_displproj}" \
    --projout="${xml_displthres}" \
    --threshold=0.6

echo "Step 5: places tiles in the image space using a globally optimal tiles placement algorithm."
# --algorithm can be MST SCANV SCANH
terastitcher \
    --mdata_bin=/dev/null \    # Important! Avoids creation of file which confuses subequent teratools calls.
    --placetiles \
    --noprogressbar \
    --projin="${xml_displthres}" \
    --projout="${xml_placetiles}"

echo "${xml_placetiles}"
