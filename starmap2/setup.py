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
        'cloud-volume',
        'cupy-cuda100',
        'cython',
        'dask[array]',
        'dask_image',
        'edt',
        'flowdec[tf_gpu]',
        'fsspec',
        'gcsfs',
        'h5py',
        'jinja2',
        'mahotas',
        'numba',
        'numpy',
        'pandas',
        'pyarrow',
        'pyopencl',
        'pyyaml',
        'scikit-image',
        'scipy',
        'silx[all]',
        'tables',
        'tensorflow-gpu',
        'tinybrain',
        'trackpy',
        'zarr',
    ],
)
