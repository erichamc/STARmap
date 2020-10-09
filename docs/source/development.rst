***********
Development
***********

Environment
===========

Code is written in python_ (v3.8) and uses pipenv_ to manage dependencies and
virtual environments.

Other than the ``starmap`` directory, any directory containing a ``Pipfile``
has code that needs the dependencies in the ``Pipfile``.  To setup an environment
for a given directory:

.. code-block:: bash

    cd [directory]
    pipenv install --dev  # --dev optional if you want extra development pacakges
    pipenv shell  # Starts a new shell in the virtual environment.
    pipenv install # Only needs to be done the first time.


Updating starmap dependencies
=================================

The ``starmap`` directory contains a release library, and needs special care
to update its dependencies.   The ``Pipfile`` tracks the dev dependencies, but
the main code dependencies are tracked in ``starmap/setup.py``.
After dependencies are changed, run the following
command to update both the ``starmap/Pipfile.lock`` and ``starmap/requirements.txt``.

.. code-block:: bash

    cd starmap
    ./upgrade_deps.sh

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
