#!/bin/bash
set -e

usage() { echo "Usage: $0 bin_dir xml_file"; exit 1; }

[ $# == 2 ] || usage

bin_dir="${1}"
xml_file="${2}"
script_dir="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"

data_dir="$(dirname ${xml_file})"
cd "${data_dir}"

xml="$(basename ${xml_file})"
xml_intermediate="${xml%.xml}_FirstStep.xml"
xml_final="${xml%.xml}_Out.xml"
stitched_img="${xml%.xml}_StitchedImage.ims"
mdata_bin="mdata.bin"

metadata_img="${xml_orig%.xml}_F00.ims"

rm -f \
    "${xml_intermediate}" \
    "${xml_final}" \
    "${stitched_img}" \
    "${mdata_bin}"

${bin_dir}terastitcher \
    -1 \
    --projin="${xml}" \
    --projout="${xml_intermediate}" \
    --imin_channel=0 \
    --imin_plugin=IMS_HDF5 \
    --volin_plugin="TiledXY|3Dseries" \
    --imout_depth=16

${bin_dir}terastitcher \
    -2 -3 -4 -5 \
    --projin="${xml_intermediate}" \
    --projout="${xml_final}" \
    --imin_channel=0 \
    --imin_plugin=IMS_HDF5 \
    --volin_plugin="TiledXY|3Dseries" \
    --threshold=0.6 \
    --sH=24 \
    --sV=24 \
    --sD=1

${bin_dir}teraconverter \
    --imin_plugin=IMS_HDF5 \
    -s="${xml_final}" \
    -d="${stitched_img}" \
    --sfmt="TIFF (unstitched, 3D)" \
    --dfmt="HDF5 (Imaris IMS)" \
    --mdata_fname="${metadata_img}"

echo "${data_dir}/${stitched_img}"
