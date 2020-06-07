"""Details and dependencies of the starmap_db module.

Versions are pinned equal to or higher than versions used in development.
Earlier versions of these packages likely can be used.
"""

import setuptools

setuptools.setup(
    name='starmap_db',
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
        'numpy>=1.18',
        'datajoint>=0.12',
    ],
)
