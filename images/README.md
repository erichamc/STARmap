# Images

The images are built in multuple layers, with each layer adapted from an open
source project with small modifications.  Each layer's Dockerfile provides a github
link to the original Dockerfiles it was based on.

Base image for all images: ubuntu w/ nvidia, cuda, cudnn

Starmap Worker image: Add miniconda, dask base, and starmap libraries

Starmap Notebook image: Add jupyterlab base (includes miniconda), dask notebook, and starmap libraries
