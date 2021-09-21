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


The worker and notebook images are built in multiple stages, with each stage using open source project's
Dockerfile to add capability.

- NVIDIA_ The base for all images is derived from Ubuntu images, including nvidia libaries, CUDA, and CUDNN.

- Miniconda_ Package manager. It is installed slightly differently between worker and notebook, because the installation
  is done via Dockerfiles derived from Miniconda itself (worker) and Jupyter (notebook). It is unclear why Jupyter rolls
  its own.

- JupyterHub_ notebook server, including separate servers and persistent disks for each user.

- Dask_: Full dask installation, plus notebook extensions for starmap_notebook image

- Starmap: Full starmap libaries, plus dependencies. Of note are non-package-based dependencies like Google Cloud
  Command Line utilities, Igneous, and Terastitcher. Several python packages without wheels for the linux platform
  are custom built.

Building Images
===============

Docker images are created using the ``make`` system, and are tagged using the git tag of the repository.
Make sure the repo isn't dirty, or you will end up with odd looking docker container tags
(e.g. ``2021.8.1-5.gc41988e.dirty``.  Then, from the top-level directory, execute ``make push``.
The images are pushed to Google's Cloud Repository, so make sure you are using an account with the
necessary priveleges.  It can take many 20 minutes for an initial build. Subsequent builds which only
change the starmap codebase are much faster.

.. _NVIDIA: https://hub.docker.com/r/nvidia/cuda
.. _Dask: https://dask.org/
.. _Dask Gateway: https://gateway.dask.org/
.. _JupyterHub: https://jupyter.org/hub
.. _Neuroglancer: https://github.com/google/neuroglancer
.. _Flask: https://flask.palletsprojects.com/
.. _Miniconda: https://docs.conda.io/en/latest/miniconda.html
