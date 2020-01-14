#/bin/bash
python3 /home/roat/STARmap/starmap/starmap/stitching/flip_xml.py \
    --input 2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP.xml \
    --output=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip.xml

terastitcher --import --noprogressbar \
    --projin=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip.xml \
    --projout=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip_import.xml \
    --imin_channel=0 --imin_plugin=IMS_HDF5 --imout_depth=16 '--volin_plugin=TiledXY|3Dseries'

USECUDA_X_NCC=1 /usr/local/cuda-10.0/bin/nvprof terastitcher \
    --displcompute --noprogressbar \
    --projin=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip_import.xml \
    --projout=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip_displcompute.xml \
    --imin_channel=0 --imin_plugin=IMS_HDF5 \
    '--volin_plugin=TiledXY|3Dseries' \
    --algorithm=MIPNCC --sH=9 --sV=9 --sD=1

#    --ref1=-2 --ref2=1 --ref3=3 --vxl1=-0.3 --vxl2=0.3 --vxl3=1.81

terastitcher --displproj --noprogressbar \
    --projin=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip_displcompute.xml \
    --projout=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip_displproj.xml

terastitcher --displthres --noprogressbar \
    --projin=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip_displproj.xml \
    --projout=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip_displthres.xml \
    --threshold=0.6

terastitcher --placetiles --noprogressbar \
    --projin=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip_displthres.xml \
    --projout=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip_placetiles.xml

mpirun -n 36 --allow-run-as-root python /usr/local/bin/Paraconverter2.3.3.py \
    -s=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip_placetiles.xml \
    -d=stitched '--sfmt=TIFF (unstitched, 3D)' '--dfmt=TIFF (tiled, 4D)' \
    --height=2048 --width=2048 --depth=256 --fixed_tiling

# teraconverter \
#     -s=2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_flip_placetiles.xml \
#     -d=stitched.ims --imin_plugin=IMS_HDF5 \
#     '--sfmt=TIFF (unstitched, 3D)' '--dfmt=HDF5 (Imaris IMS)' \
#     --mdata_fname="2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP_F00.ims" \
#     --V0=0 --V1=512 --H0=0 --H1=512
