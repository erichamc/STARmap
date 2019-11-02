# TODO: Productionize this parallel stitcher from Ailey.

terastitcher --test \
  --projin="Z:\2019-08-26\Im10x_Mus_COLM_ChunZhao_20190826_210159\VW0_GridCorr\xml_import.xml" \
  --imout_depth=16 \
  --sparse_data

mkdir "\\DLab-server-03\COLM_2_Stitched\2019-08-26\Im10x_Mus_COLM_ChunZhao_20190826_210159\Para_Stitched_ch0"

SET /P continue="Is the result correct (y/n)?"

IF NOT %continue% == y EXIT

del mdata.bin

mpiexec \
    -n 8 \
    python D:\Software\Parastitcher\parastitcher2.0.1.py \
    -2 \
    --projin="Z:\2019-08-26\Im10x_Mus_COLM_ChunZhao_20190826_210159\VW0_GridCorr\xml_import.xml" \
    --projout="xml_displcomp.xml" \
    --sV=60 \
    --sH=100 \
    --sD=5 \
    --subvoldim=60 \
    --sparse_data \
    --exectimes \
    --exectimesfile="t_displcomp"

terastitcher \
    --displproj \
    --projin="xml_displcomp.xml" \
    --projout=xml_displproj \
    --sparse_data

terastitcher \
    --displthres \
    --projin="xml_displproj.xml" \
    --projout=xml_displthres \
    --threshold=0.3 \
    --sparse_data

python D:\Software\Parastitcher\global_opt_matrix3.py \
    -s=xml_displthres.xml \
    -d=xml_merging.xml

mpiexec \
    -n 7 \
    python D:\Software\Parastitcher\paraconverter2.2.2.py \
    --s="xml_merging.xml" \
    --d="\\DLab-server-03\COLM_2_Stitched\2019-08-26\Im10x_Mus_COLM_ChunZhao_20190826_210159\Para_Stitched_ch0" \
    --sfmt="TIFF (unstitched, 3D)" \
    --dfmt="TIFF (series, 2D)" \
    --height=8774 \
    --width=5770 \
    --depth=52

@echo Channel 0 stitched

mkdir "\\DLab-server-03\COLM_2_Stitched\2019-08-26\Im10x_Mus_COLM_ChunZhao_20190826_210159\Para_Stitched_ch1"

copy xml_merging.xml xml_merging_ch1.xml

python D:\Software\Update_Ch_Num.py --filename xml_merging_ch1.xml --num_in 0 --num_out 1

python D:\Software\Update_Ch_Num.py --filename mdata.bin --num_in 0 --num_out 1

mpiexec -n 7 python D:\Software\Parastitcher\paraconverter2.2.2.py \
    --s="xml_merging_ch1.xml" \
    --d="\\DLab-server-03\COLM_2_Stitched\2019-08-26\Im10x_Mus_COLM_ChunZhao_20190826_210159\Para_Stitched_ch1" \
    --sfmt="TIFF (unstitched, 3D)" \
    --dfmt="TIFF (series, 2D)" \
    --height=8774 \
    --width=5770 \
    --depth=52

@echo channel 1 stitched

mkdir "\\DLab-server-03\COLM_2_Arivis\2019-08-26\Im10x_Mus_COLM_ChunZhao_20190826_210159"

python D:\Software\Watchdog\Rename_Files_Only.py \\DLab-server-03\COLM_2_Stitched\2019-08-26\Im10x_Mus_COLM_ChunZhao_20190826_210159

REM python D:\Software\Watchdog\Watchdog_for_COLM_GridCorr.py \\DLab-server-03\COLM_2_Stitched\2019-08-26\Im10x_Mus_COLM_ChunZhao_20190826_210159 \\DLab-server-03\COLM_2_Arivis\2019-08-26\Im10x_Mus_COLM_ChunZhao_20190826_210159_GridCorr.sis

for /d %G in ("Z:\2019-08-26\Im10x_Mus_COLM_ChunZhao_20190826_210159\VW0_GridCorr\LOC*") do rd /s "%~G"