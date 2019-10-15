#!/bin/bash
set -e

usage() { echo "Usage: $0 bin_dir xml_base"; exit 1; }

[ $# == 2 ] || usage

bin_dir="${1}"
xml_base="${2}"
script_dir="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"

data_dir="$(dirname ${xml_base})"
cd "${data_dir}"

for xml_orig in ${xml_base}{_?,}.xml; do

    xml_orig="$(basename ${xml_orig})"
    echo "Working on ${xml_orig}"

    xml="${xml_orig%.xml}_flip.xml"
    xml_intermediate="${xml%.xml}_FirstStep.xml"
    xml_final="${xml%.xml}_Out.xml"
    stitched_img="${xml%.xml}_StitchedImage.ims"
    mdata_bin="mdata.bin"

    metadata_img="${xml_orig%.xml}_F00.ims"

    rm -f \
        "${xml}" \
        "${xml_intermediate}" \
        "${xml_final}" \
        "${stitched_img}" \
        "${mdata_bin}"

    python ${script_dir}/flip_xml.py --input ${xml_orig} --output ${xml}

    ${bin_dir}/terastitcher \
        -1 \
        --projin="${xml}" \
        --projout="${xml_intermediate}" \
        --imin_channel=0 \
        --imin_plugin=IMS_HDF5 \
        --volin_plugin="TiledXY|3Dseries" \
        --imout_depth=16

    ${bin_dir}/terastitcher \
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

    ${bin_dir}/teraconverter \
        --imin_plugin=IMS_HDF5 \
        -s="${xml_final}" \
        -d="${stitched_img}" \
        --sfmt="TIFF (unstitched, 3D)" \
        --dfmt="HDF5 (Imaris IMS)" \
        --mdata_fname="${metadata_img}"
done
