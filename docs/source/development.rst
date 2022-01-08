***********
Development
***********

Environment
===========

Code is written in python_ (v3.8) and uses pipenv_ to manage dependencies and
virtual environments.

Any directory containing a ``Pipfile`` has code that needs the dependencies
in the ``Pipfile``.  To setup an environment for a given directory:

.. code-block:: bash

    cd [directory]
    pipenv install --dev  # --dev optional if you want extra development pacakges
    pipenv shell  # Starts a new shell in the virtual environment.
    pipenv install # Only needs to be done the first time.


Updating dependencies
=====================

The python packages (``starmap``, ``frontend``, ``docs``, and
``infrastructure/apps/cloud_function/code``) maintain its direct dependencies
within a ``Pipfile``.  For released packages, the dependencies are in the
``setup.py`` file, and the Pipfile references the package itself.

A full list of dependencies is generated in the ``Pipfile.lock`` file for
reproducibility.  The list of dependencies, a dependency graph, and package
licenses is recreated using:

.. code-block:: bash

    ./requirements_update.sh <directory>

Large File Storage
==================

Large files are stored using two different systems.

1. Required files are
stored in `Git LFS`_, and will automatically be checked out when the
repository is cloned if Git LFS is installed.  The cellpose models fall
into this category.

2. Optional files are stored in `Data Version Control`_.  These include
files used in large regression tests, and are *not* checked out when cloning
the repository.  To run these tests, the data nees to be separate pulled.

Git LFS
-------

Large files required for StarMap operation are stored within
`Git LFS`_.   First install Git LFS, and then do a second install
for your user with the following command.  (Yes, both operations are
called ``install`` to make things confusing.)  With Git LFS properly
installed, the files will automatically be downloaded when cloning
ths repository.

.. code-block:: bash

    git lfs install


Data Version Control
--------------------

Some of the bigger regression tests use large files that are tracked via
`Data Version Control`_ (DVC).  These tests will be skipped if the
data is not checked out.  To run these tests, `install DVC`_ and then
issue the following command from within the repository:

.. code-block:: bash

    dvc pull


Git Submodules
===============

The neuroglancer viewer is built from a `git submodule`_.  In order to check
out the submodule code, run the following within the repository.

.. code-block:: bash

    git submodule init
    git submodule update

.. _Python: https://www.python.org/
.. _pipenv: https://docs.pipenv.org/
.. _git submodule: https://git-scm.com/book/en/v2/Git-Tools-Submodules
.. _Data Version Control: https://dvc.org/
.. _install DVC: https://dvc.org/doc/install
