************
Terastitcher
************

The initial processing of data uses Terastitcher_ to combine overlapping fields of view
into a single large dataset.  At the moment, the terastitcher binaries and scripts are
not in source control (TODO: add to repo).  The binaries are kept in gzipped tar files in
Google Cloud at `gs://starmap-prod/source_code`, and downloaded onto the Docker image.

If a patch is necessary and the binaries need to be built from scratch, the instructions
are:

- Fork the Terastitcher git repo, clone it, and commit your changes.  Note your commit
  id for tracking what has been built.

- Setup the build.  The following step will check that the necessary dependencies
  have been installed.  CUDA is a major dependency for the major speed-ups that complete
  with using a GPU for the solution phase.  Note that the build requires an older version
  (version 8) of gcc than is installed on modern systems.  Finally, note that in addition
  to the core `terastitcher` binary, the `teraconverter` and `mergedisplacements` are
  required.  While we no longer work on IMS_HDF5, it can be helpful to have the IMS_HDF5
  plugin installed.

    .. code-block:: bash

        cmake \
            -DCMAKE_C_COMPILER=/usr/bin/gcc-8 \
            -DCMAKE_CXX_COMPILER=/usr/bin/g++-8 \
            -DWITH_CUDA=1 \
            -DWITH_IO_PLUGIN_IMS_HDF5:BOOL=1 \
            -DWITH_UTILITY_MODULE_teraconverter:BOOL=1 \
            -DWITH_UTILITY_MODULE_mergedisplacements:BOOL=1 \
            -DWITH_UTILITY_MODULE_volumeconverter:BOOL=1 \
            -S src/ -B build

- Build!

    .. code-block:: bash

        cd build
        make # to build in parallel, use `make -j <njobs>`

- Create gzipped tarfile that includes the following files:

    .. code-block:: bash

        tar -zcvf /tmp/terastitcher-<commit-7digit-id>.tgz \
            -C bin terastitcher teraconverter mergedisplacements \
            -C ../../src/utils/pyscripts paraconverter.py Parastitcher.py
        gsutil cp \
            /tmp/terastitcher-<commit-7digit-id>.tgz \
            gs://starmap-prod/source_code

- Update the Dockerfile gzip-tar reference with the new commit id.
