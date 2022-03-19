"""Details and dependencies of the starmap module.

Versions are pinned equal to or higher than versions used in development.
Packages pinned to a specific version will need exactly that version.
Packages with ">=" might be usable with earlier versions, but this is untested.
"""

import setuptools

import versioneer

setuptools.setup(
    name="starmap",
    version=versioneer.get_version(),
    cmdclass=versioneer.get_cmdclass(),
    author="Chris Roat",
    author_email="croat@stanford.edu",
    description="STARmap processing pipeline",
    url="https://github.com/erichamc/STARmap",
    packages=setuptools.find_packages(),
    classifiers=[
        "Development Status :: 1 - Planning",
        "Programming Language :: Python :: 3.7",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.7",
    scripts=[
        "starmap/pipeline/starmap_runner.py",
        "starmap/pipeline/starmap_scavenger.py",
    ],
    package_data={
        "starmap": ["segmentation/cellpose_models/*"],
    },
    install_requires=[
        # Direct dependencies
        # Cellpose is a custom version which removes global logging.
        "cellpose @ git+https://github.com/deisseroth-lab/cellpose.git@34258c92d1db819cb522ed296a86f9dace64b02d",
        "cupy-cuda112>=9.1",
        "cucim @ git+https://github.com/rapidsai/cucim.git@f0ad6c70c63af5418cfdd3e43278a40f2e42a274#egg=cucim&subdirectory=python/cucim",
        "dask[complete]==2022.1.0",
        "dask_gateway==0.9.0",
        "dask_image>=0.6",
        # Datajoint is a custom version which adds support for fsspec, `owned_filepath`, and longer error stacks.
        "datajoint @ git+https://github.com/deisseroth-lab/datajoint-python.git@97b002648b30d7d8cc9488e0843a6a3a3263156d",  # noqa
        "gcsfs>=0.8",
        "h5py>=2.10",
        "kubernetes>=21.7.0",
        "lmfit>=1.0.0",
        "mpi4py==3.0.3",
        "numpy>=1.20.2",
        "pandas>=1.0",
        "pyarrow>=0.16",
        "prometheus_client>=0.11",
        "scikit-image>=0.17",
        "scikit-learn>=0.24",
        "scipy>=1.4",
        "stringcase",
        "tenacity>=7",
        "tensorstore==0.1.11",
        "tifffile>=2020.2.16",
        "trackpy>=0.4",
        "zarr>=2.4",
        # Underlying technologies not always listed as direct dependencies.
        "cloudpickle>=1.3",
        "cython>=0.29",
        "imagecodecs>=2020.2.18",
        "fsspec>=2021.4.0",
        "numba>=0.48",
        "tables>=3.6",
    ],
    extras_require={"test": ["pytest", "pytest-benchmark"]},
)