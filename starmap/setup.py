"""Details and dependencies of the starmap module.

Versions are pinned equal to or higher than versions used in development.
Earlier versions of these packages can be used.
"""

import setuptools

setuptools.setup(
    name='starmap',
    version='0.0.1',
    author='Chris Roat',
    author_email='croat@stanford.edu',
    description='STARmap processing pipeline',
    url='https://github.com/erichamc/STARmap',
    packages=setuptools.find_packages(),
    classifiers=[
        'Development Status :: 1 - Planning',
        'Programming Language :: Python :: 3.7',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.7',
    install_requires=[
        'cellpose @ git+https://github.com/deisseroth-lab/cellpose.git@cbce0b4339e9d2fb1a0a96eaf74e60970a74a0fc',
        'cloudpickle>=1.3',
        'cloud-volume>=1.17',
        'csaps>=0.11',
        'cupy-cuda101>=7.7.0',  # TODO: Make this cuda version agnostic
        'cupyimg @ git+https://github.com/deisseroth-lab/cupyimg.git@aed7f7cb5d6284bcbd5e7758b1a4f9a1f2741d5a',
        'cython>=0.29',
        'dask[complete]>=2.18',
        'distributed>=2.18',
        'dask_image>=0.2',
        'datajoint>=0.12',
        'fast_upfirdn>=0.2',
        'flowdec[tf_gpu]>=1.1',
        'fsspec>=0.7',
        'gcsfs>=0.6',
        'h5py>=2.10',
        'igneous @ git+https://github.com/seung-lab/igneous.git@e2e1db31f60331420f72c958cedb7932a84fe6ef',
        'imagecodecs>=2020.2.18',
        'mahotas>=1.4',
        'mpi4py>=3',
        'neuroglancer>=2.10',
        'numba>=0.48',
        'numpy>=1.18',
        'pandas>=1.0',
        'pyarrow>=0.16',
        'pymysql>=0.9',
        'scikit-image>=0.17',
        'scipy>=1.4',
        'tables>=3.6',
        'task-queue>=2.1.0',
        'tensorflow-gpu>=2.1',
        'tifffile>=2020.2.16',
        'tornado',
        'trackpy>=0.4',
        'xarray>=0.15',
        'zarr>=2.4',
    ],
)
