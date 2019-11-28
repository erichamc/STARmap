#!/bin/bash
#
# Runs Terastitcher binaries to stitch together IMS images, provided the XML output of the microscope.
#
# NOTE: The original XML file has its layout flipped in both x- and y-directions, as compared to what
# terastitcher is expecting.  The flip_xml.py script is used to create a new, corrected XML file prior
# to stitching.

set -e  # Exit script whenever any command inside the script fails.
set -x  # Output the command being run

usage() { echo "Usage: $0 [xml_file] [merge_channel] [align_params]"; exit 1; }
[ $# == 3 ] || usage
xml_file="${1}"
merge_channel="${2}"
align_params="${3}"
xml_orig=$(basename "${xml_file}")

# Output files for the various stages of the stitching pipeline.
xml="${xml_orig%.xml}_flip.xml"
xml_import="${xml%.xml}_import.xml"
xml_displcompute="${xml%.xml}_displcompute.xml"
xml_displproj="${xml%.xml}_displproj.xml"
xml_displthres="${xml%.xml}_displthres.xml"
xml_placetiles="${xml%.xml}_placetiles.xml"
exectimes="${xml%.xml}_displcompute_exectimes"

# Metadata from an image is necessary for the final step.
mdata_fname=$(find * -maxdepth 1 -type f -regex "${xml_orig%.xml}_F0+.ims")

# Terastitcher binaries must be run from the directory containing the data.
cd "$(dirname ${xml_file})"

# Final output
#stitched_dest_parallel="${xml%.xml}_stitched_parallel"
#mkdir -p "${stitched_dest_parallel}"
stitched_img="${xml%.xml}_stitched.ims"

# Creates an updated XML file.
script_dir="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
python3 "${script_dir}/flip_xml.py" --input "${xml_orig}" --output="${xml}"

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
terastitcher \
    --displcompute \
    --noprogressbar \
    --projin="${xml_import}" \
    --projout="${xml_displcompute}" \
    --imin_channel=${merge_channel} \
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

# NOTE: Step 6 of a Terastitcher pipeline is best handled by Teraconverter
echo "Step 6: merges tiles at different resolutions."
# --algorithm can be NOBLEND SINBLEND STACKMARGIN

# # Parallel output of a hierarchy of tiff files representing a 4-D tiling.
# # Need to use a multi-file `dfmt` (NOT hdf5/IMS) when operating in parallel,
# # unless writing out with MPI-IO on a filesystem with parallel writes (i.e. Lustre).
# mpirun \
#     -n $(nproc) \
#     --allow-run-as-root \
#     python2 /usr/local/bin/paraconverter2.2.2.py \
#     -s="${xml_placetiles}" \
#     -d="${stitched_dest_parallel}" \
#     --sfmt="TIFF (unstitched, 3D)" \
#     --dfmt="TIFF (tiled, 4D)" \
#     --height=4096 \
#     --width=4096 \
#     --depth=16

# # Provide the name of the output directory to downstream processing scripts.
# echo $(realpath "${stitched_dest_parallel}")
teraconverter \
    --noprogressbar \
    -s="${xml_placetiles}" \
    -d="${stitched_img}" \
    --sfmt="TIFF (unstitched, 3D)" \
    --dfmt="HDF5 (Imaris IMS)" \
    --mdata_fname="${mdata_fname}" \
    --clist=${merge_channel} \
    --D0=10 \
    --D1=15
