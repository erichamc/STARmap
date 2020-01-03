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
    # NOTE: Should be kept in sync with Pipfile
    install_requires=[
        'cython',
        'dask[array]',
        'dask_image',
        'edt',
        'h5py',
        'mahotas',
        'numba',
        'numpy',
        'pandas',
        'pyarrow',
        'scikit-image',
        'scipy',
        'tables',
        'trackpy',
    ],
)
