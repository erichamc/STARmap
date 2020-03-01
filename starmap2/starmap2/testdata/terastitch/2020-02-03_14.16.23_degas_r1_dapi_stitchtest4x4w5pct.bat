@PUSHD %~dp0
@del ".\mdata.bin" >nul 2>&1
@WHERE /q terastitcher.exe teraconverter.exe
@IF %ERRORLEVEL% NEQ 0 (
    @ECHO The terastitcher.exe or teraconverter.exe application is missing. Please see the Fusion User Guide for further information.
    @PAUSE
    @EXIT /B
) ELSE (
    @ECHO Running terastitcher.exe...
    @"terastitcher.exe" -1 --imin_channel=0 --projin=".\2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct.xml" --projout=".\2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct_FirstStep.xml" --volin_plugin="TiledXY|3Dseries" --imout_depth=16 --imin_plugin=IMS_HDF5
)
@IF %ERRORLEVEL% NEQ 0 (
    @ECHO Error occured while executing first step of terastitcher.exe
    @PAUSE
    @EXIT /B
) ELSE (
    @"terastitcher.exe" --imin_channel=0 --volin_plugin="TiledXY|3Dseries" --imin_plugin=IMS_HDF5 --projin=".\2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct_FirstStep.xml" --projout=".\2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct_Out.xml" --threshold=0.6 -2 -3 -4 -5 --sH=50 --sV=50 --sD=1
)
@IF %ERRORLEVEL% NEQ 0 (
    @ECHO Error occured while executing 1-5 steps of terastitcher.exe
    @PAUSE
    @EXIT /B
)
@del ".\2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct_StitchedImage.ims" >nul 2>&1
@"teraconverter.exe" -s=".\2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct_Out.xml" -d=".\2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct_StitchedImage.ims" --imin_plugin=IMS_HDF5 --sfmt="TIFF (unstitched, 3D)" --dfmt="HDF5 (Imaris IMS)" --mdata_fname=".\2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct_F00.ims"
@IF %ERRORLEVEL% NEQ 0 (
    @ECHO Error occured while executing teraconverter.exe
    @PAUSE
    @EXIT /B
)
@POPD
