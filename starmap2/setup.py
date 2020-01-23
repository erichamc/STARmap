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
        'Programming Language :: Python :: 3.6',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.6',
    # NOTE: Should be kept in sync with Pipfile and Dockerfile
    install_requires=[
        'cloud-volume>=1.4.0',
        'cupy-cuda101',
        'cython',
        'dask[complete]>=2.9.1',
        'dask_image==0.2.0',
        'edt',
        'flowdec[tf_gpu]==1.1.0',
        'fsspec',
        'gcsfs',
        'graphviz',
        'h5py',
        'jinja2',
        'mahotas',
        'numba',
        'numpy==1.17.3',
        'opencv-contrib-python-nonfree-headless',
        'pandas==0.25.2',
        'pyarrow',
        'pyopencl==2019.1.2',
        'scikit-image==0.16.2',
        'scipy==1.4.1',
        'tables',
        'tensorflow-gpu==2.1.0',
        'tinybrain',
        'trackpy',
        'zarr',
    ],
)
