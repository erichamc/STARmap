"""Details and dependencies of the starmap module.

Versions are pinned equal to or higher than versions used in development.
Earlier versions of these packages can be used.
"""

import setuptools

setuptools.setup(name='starmap2',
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
                     'cloudpickle>=1.3',
                     'cloud-volume>=1.9,<1.10',
                     'csaps>=0.11',
                     'cython>=0.29',
                     'dask[complete]>=2.15',
                     'distributed>=2.15.2',
                     'dask_image>=0.2',
                     'edt>=2',
                     'fast_upfirdn>=0.2',
                     'fsspec>=0.7',
                     'gcsfs>=0.6',
                     'graphviz>=0.14',
                     'h5py>=2.10',
                     'imagecodecs>=2020.2.18',
                     'mahotas>=1.4',
                     'mpi4py>=3',
                     'neuroglancer>=2.6',
                     'numba>=0.48',
                     'numpy>=1.18',
                     'pandas>=1.0',
                     'pyarrow>=0.16',
                     'pymysql>=0.9',
                     'scikit-image>=0.17',
                     'scipy>=1.4',
                     'sqlalchemy>=1.3',
                     'sqlalchemy-utils>=0.36',
                     'stringcase>=1.2',
                     'tables>=3.6',
                     'tifffile>=2020.2.16',
                     'tornado>=5.1,<6',
                     'trackpy>=0.4',
                     'xarray>=0.15',
                     'zarr>=2.4',
                 ],
                 extras_require={
                     'mysql': ['pymysql'],
                     'gpu': [
                         'cupy>=7.3',
                         'cupyimg @ https://github.com/deisseroth-lab/cupyimg/archive/master.zip',
                         'flowdec[tf_gpu]>=1.1',
                         'tensorflow-gpu>=2.1',
                     ],
                 })
