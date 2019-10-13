#!/bin/bash
set -e

proj=20190716_ofc36_thinsection
bindir=~/bin
datadir=/mnt/ssd/data/raw

projin=${proj}.xml
proj1=${proj}_FirstStep.xml
projout=${proj}_Out.xml
stitched=${proj}_StichedImage.ims
metadata=${proj}_F00.ims

cd ${datadir}/${proj}

# ${bindir}/terastitcher \
#     -1 \
#     --imin_channel=0 \
#     --projin="${projin}" \
#     --projout="${proj1}" \
#     --volin_plugin="TiledXY|3Dseries" \
#     --imout_depth=16 \
#     --imin_plugin=IMS_HDF5

# ${bindir}/terastitcher \
#     --imin_channel=0 \
#     --volin_plugin="TiledXY|3Dseries" \
#     --imin_plugin=IMS_HDF5 \
#     --projin="${proj1}" \
#     --projout="${projout}" \
#     --threshold=0.6 \
#     -2 -3 -4 -5 \
#     --sH=24 \
#     --sV=24 \
#     --sD=1

# rm -f ${stitched}

# ${bindir}/teraconverter \
#     -s="${projout}" \
#     -d="${stitched}" \
#     --imin_plugin=IMS_HDF5 \
#     --sfmt="TIFF (unstitched, 3D)" \
#     --dfmt="HDF5 (Imaris IMS)" \
#     --mdata_fname="${metadata}"
