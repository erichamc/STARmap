#!/bin/bash
#
# Runs Terastitcher binaries to convert IMS images to TIFF files, provided an XML solution to stitching.

set -e  # Exit script whenever any command inside the script fails.
set -x  # Output the command being run

usage() { echo "Usage: $0 [xml_file] [output_subdir] [num_threads] [depth] [height] [width]"; exit 1; }
[ $# == 6 ] || usage
xml_file="${1}"
output_subdir="${2}"
num_threads="${3}"
depth="${4}"
height="${5}"
width="${6}"

# Final output
mkdir -p "${output_subdir}"

# NOTE: Step 6 of a Terastitcher pipeline is best handled by Teraconverter
echo "Step 6: merges tiles at different resolutions."
# --algorithm can be NOBLEND SINBLEND STACKMARGIN

# Parallel output of a hierarchy of tiff files representing a 4-D tiling.
# Need to use a multi-file `dfmt` (NOT hdf5/IMS) when operating in parallel,
# unless writing out with MPI-IO on a filesystem with parallel writes (i.e. Lustre).
mpirun \
    -n ${num_threads} \
    --allow-run-as-root \
    python /usr/local/bin/paraconverter2_3_4.py  \
    -s="${xml_file}" \
    -d="${output_subdir}" \
    --sfmt="TIFF (unstitched, 3D)" \
    --dfmt="TIFF (tiled, 4D)" \
    --height=${height} \
    --width=${width} \
    --depth=${depth} \
    --fixed_tiling
