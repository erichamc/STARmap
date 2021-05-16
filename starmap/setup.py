"""Details and dependencies of the starmap module.

Versions are pinned equal to or higher than versions used in development.
Earlier versions of these packages can be used.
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
    scripts=["starmap/pipeline/pipeline_runner.py"],
    install_requires=[
        # Direct dependencies
        # Cellpose is a custom version which includes the model data as part of the package.
        "cellpose @ git+https://github.com/deisseroth-lab/cellpose.git@2e738880316ca39c61a5cb39fd9284fcb39ee555",
        "cloud-volume>=1.17",
        "cupy-cuda101==8.2.0",
        # cupyimg is not released.
        "cupyimg @ git+https://github.com/mritools/cupyimg.git@679aed211203fcdb17bc58eb655b907c67aea70c",
        "dask[complete]==2021.5.0",
        "dask_gateway==0.9.0",
        "datajoint>=0.12",
        "distributed==2021.5.0",
        "h5py>=2.10",
        # igneous is not released.  When updating, verify igenous cluster is also updated.
        "igneous @ git+https://github.com/seung-lab/igneous.git@e2e1db31f60331420f72c958cedb7932a84fe6ef",
        "lmfit>=1.0.0",
        "mpi4py==3.0.3",
        "neuroglancer>=2.21",
        "numpy>=1.20.2",
        "pandas>=1.0",
        "pyarrow>=0.16",
        "pymysql>=0.9",
        "scikit-image>=0.17",
        "scipy>=1.4",
        "task-queue>=2.1.0",
        "tifffile>=2020.2.16",
        "trackpy>=0.4",
        "xarray>=0.15",
        "zarr>=2.4",
        # Underlying technologies not always listed as direct dependencies.
        "cloudpickle>=1.3",
        "cython>=0.29",
        "imagecodecs>=2020.2.18",
        "fsspec>=2021.4.0",
        "gcsfs>=0.8",
        "numba>=0.48",
        "tables>=3.6",
        # Dependencies of git repos that are not setup to correctly get their deps.
        # These are the packages not already pulled in by other dependencies.
        # igneous
        "google-cloud-logging",
        "kimimaro==2.0.3",  # igneous NEEDS numpy in your env first!  BAD!!!!
        "tinybrain",
        "zmesh>=0.3.0",
    ],
)
