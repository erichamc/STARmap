*****************
Docker Containers
*****************

Overview
========

There are four images built:

**starmap_worker**
    Includes the starmap library and its dependencies, including dask installation. The worker is deployed by the
    `Dask Gateway`_ as worker containers in a dask cluster.

**starmap_notebook**
    Includes a similar setup as the worker, plus a Jupyter installation and Dask Notebook extensions. The
    notebook is deployed by JupyterHub_ for each user.

**starmap_viewer**
    Neuroglancer_ web-app for viewing data output from the intermediate stages of image processing pipeline.

**starmap_frontend**
    A Flask_ app that interacts with the database to define pipelines.


The worker and notebook images are built in multuple layers, with each layer adapted from an open source project with small modifications.

- NVIDIA_ The base for all images is derived from Ubuntu images, including nvidia libaries, CUDA, and CUDNN.

- Miniconda_ Package manager. It is installed slightly differently between worker and notebook, because the installation
  is done via Dockerfiles derived from Miniconda itself (worker) and Jupyter (notebook). I do not know why Jupyter rolls
  its own.

- JupyterHub_ notebook server, including separate servers and persistent disks for each user.

- Dask_: Full dask installation, plus notebook extensions for starmap_notebook image

- Starmap: Full starmap libaries, plus dependencies. Of note are non-package-based dependencies like Google Cloud
  Command Line utilities and Terastitcher. Several python packages with C/C++ or GPU library dependencies are custom
  built.

Building Images
===============

From the top-level directory, simply execute ``make``.  It can take many tens of minutes for an initial build.
Subsequent builds which only change the starmap codebase should be much faster.

.. code-block:: bash
    make

.. _Dask: https://dask.org/
.. _Dask Gateway: https://gateway.dask.org/
.. _Jupyter Hub: https://jupyter.org/hub
.. _Neuroglancer: https://github.com/google/neuroglancer
.. _Flask: https://flask.palletsprojects.com/
.. _Miniconda: https://docs.conda.io/en/latest/miniconda.html
