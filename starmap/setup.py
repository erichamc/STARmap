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
        'Programming Language :: Python :: 3.6',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.6',
    # NOTE: Should be kept in sync with Pipfile
    install_requires=[
        'cloud-volume',
        'cython',
        'dask[array]',
        'datajoint',
        'flowdec[tf_gpu]',
        'google-cloud-logging',
        'google-cloud-storage',
        'h5py',
        'mahotas',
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
        'trackpy==0.4.2rc2',
    ],
    extras_require={
        'apache-beam': ['apache-beam[gcp]'],
    },
)
