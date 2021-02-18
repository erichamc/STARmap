"""Details and dependencies of the starmap module.

Versions are pinned equal to or higher than versions used in development.
Earlier versions of these packages can be used.
"""

import setuptools
import versioneer

setuptools.setup(
    name='starmap-frontend',
    version=versioneer.get_version(),
    cmdclass=versioneer.get_cmdclass(),
    author='Chris Roat',
    author_email='croat@stanford.edu',
    description='STARmap frontend',
    url='https://github.com/erichamc/STARmap',
    packages=setuptools.find_packages(),
    classifiers=[
        'Development Status :: 1 - Planning',
        'Programming Language :: Python :: 3.7',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.7',
    install_requires=[
        "bokeh",
        'datajoint>=0.12',
        'flask',
        'flask-breadcrumbs',
        'flask-dance',
        'flask-moment',
        'flask-wtf',
        'gcsfs',
        'holoviews',
        'numpy',
        'scikit-image',
        'stringcase',
        'wtforms',
        'xarray',
        'zarr',
        'dask[array,dataframe]>=2.30',
    ],
)
