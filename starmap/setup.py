"""Details about starmap module."""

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
        'Programming Language :: Python :: 3.6',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.6',
    # NOTE: Should be kept in sync with Pipfile
    install_requires=[
        'cloud-volume',
        'cython',
        'dask[array]',
        'dask_image',
        'datajoint==0.12.dev9',
        'deprecated',
        'edt',
        'flowdec[tf_gpu]',
        'google-cloud-logging',
        'google-cloud-storage',
        'h5py',
        'mahotas',
        'mpi4py',
        'numba',
        'numpy',
        'pandas',
        'pyarrow',
        'python-json-logger',
        'pyyaml',
        'scikit-image',
        'scipy',
        'tables',
        'tensorflow-gpu==1.14',
        'tinybrain',
        'trackpy==0.4.2',
    ],
)
