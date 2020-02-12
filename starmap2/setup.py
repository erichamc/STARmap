"""Details about starmap module."""

import setuptools

setuptools.setup(
    name='starmap2',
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
    scripts=[
        'starmap2/stitch_convert.sh',
        'starmap2/stitch_solve.sh',
    ],
    # NOTE: Should be kept in sync with Pipfile and Dockerfile
    install_requires=[
        'cloudpickle==1.2.2',
        'cloud-volume==1.6.0',
        'cupy-cuda101==7.1.1',
        'cython==0.29.14',
        'dask[complete]==2.10.1',
        'dask_image==0.2.0',
        'edt==2.0.0',
        'flowdec[tf_gpu]==1.1.0',
        'fsspec==0.6.2',
        'gcsfs==0.6.0',
        'graphviz==0.13.2',
        'h5py==2.10.0',
        'mahotas==1.4.9',
        'mpi4py==3.0.3',
        'numba==0.48.0',
        'numpy==1.17.3',
        'opencv-contrib-python-nonfree-headless==4.1.1.1',
        'pandas==0.25.2',
        'pyarrow==0.16.0',
        'pyopencl==2019.1.2',
        'scikit-image==0.16.2',
        'scipy==1.4.1',
        'tables==3.6.1',
        'tensorflow-gpu==2.1.0',
        'tinybrain==0.1.1',
        'trackpy==0.4.2',
        'zarr==2.4.0',
    ],
)
