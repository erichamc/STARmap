import setuptools

with open('README.md', 'r') as fh:
    long_description = fh.read()

setuptools.setup(
    name='starmap',
    version='0.0.1',
    author='Chris Roat',
    author_email='croat@stanford.edu',
    description='STARmap processing pipeline',
    long_description=long_description,
    long_description_content_type='text/markdown',
    url='https://github.com/erichamc/STARmap',
    packages=setuptools.find_packages(),
    classifiers=[
        'Development Status :: 1 - Planning',
        'Programming Language :: Python :: 3.7',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.7',
    # NOTE: Should be kept in sync with Pipfile
    install_requires=[
        'cython',
        'datajoint',
        'flowdec[tf]',
        'gcsfs',
        'google-cloud-logging',
        'google-cloud-storage',
        'h5py',
        'numba',
        'numpy',
        'pandas',
        'pyarrow',
        'pyyaml',
        'scikit-image',
        'scipy',
        'tables',
        'tensorflow==1.14',
        'tifffile',
        'trackpy',
    ],
    extras_require={
        'apache-beam': ['apache-beam[gcp]'],
        'datajoint': ['datajoint'],
    },
)
