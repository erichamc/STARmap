"""Details and dependencies of the starmap module.

Versions are pinned equal to or higher than versions used in development.
Earlier versions of these packages can be used.
"""

import setuptools
import versioneer

setuptools.setup(
    name="starmap-frontend",
    version=versioneer.get_version(),
    cmdclass=versioneer.get_cmdclass(),
    author="Chris Roat",
    author_email="croat@stanford.edu",
    description="STARmap frontend",
    url="https://github.com/erichamc/STARmap",
    packages=setuptools.find_packages(),
    classifiers=[
        "Development Status :: 1 - Planning",
        "Programming Language :: Python :: 3.7",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.7",
    install_requires=[
        "blinker",
        "bokeh==2.4",
        "dask_gateway==0.9.0",
        # Datajoint is a custom version which adds support for fsspec and `owned_filepath`.
        "datajoint @ git+https://github.com/deisseroth-lab/datajoint-python.git@4232bdef5bc9edbde1b06290f6d78a51e7ccb753",
        "flask",
        "flask-breadcrumbs",
        "flask-dance",
        "flask-moment",
        "flask-wtf",
        "holoviews",
        "kubernetes",
        "lxml",  # Need for pandas parsing of html.
        "neuroglancer",
        "numpy",
        "pandas",
        "scikit-image",
        "stringcase",
        "wtforms",
    ],
)
