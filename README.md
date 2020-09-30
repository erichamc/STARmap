# STARmap

STARmap processing pipeline for at-scale data.

## Overview

Main directories:

1. `cloud_functions`: Google Cloud function definitions, for monitoring _done_ files.
1. `cluster`: Setup for main GKE cluster
1. `downsample`: Setup for cluster that runs [Igneous](https://github.com/seung-lab/igneous) downsampling cluster.
1. `dask_gpu_notebook`: Base images for StarMap jupyter notebook, setup with NVIDIA GPU and [Dask](https://dask.org/)
   libraries.
1. `dask_gpu_worker`: Base images for StarMap worker node, setup with NVIDIA GPU and [Dask](https://dask.org/)
   libraries.
1. `downsample`: Deployment details for downsampling cluster, which creates cloud-volumes amenable to viewing with the
   `viewer`.
1. `frontend`: Website for access to data and metadata.
1. `psf`: Code for generating synthetic PSFs (using FIJI, installed separately)
1. `starmap`: Main library code, [DataJoint](https://datajoint.io/) metadata tables, and worker+notebook containers.
1. `viewer`: [Neuroglancer](https://github.com/google/neuroglancer) container and deployment for viewing volumetric
   data.

## Local Running

A local cluster can be started, which brings up containers for:

- [jupyterhub notebook server](http://localhost:8888) with starmap installed at
- [frontend](http://localhost:8080) for viewing metadata and linking to data visualization
- [neuroglancer viewer](http://localhost:8181)
- [downsampling queue](http://localhost:9325) and a worker
- mysql metadata database available at localhost:3306

```bash
make build
make start
```

## Testing

Unit tests cover much of the codebase, but likely not all. The goal was to strike a balance in spending time between
being nimble, being novel, and writing tests. There is good coverage of core algorithms, and decent end-to-end and
integration tests.

Some unit tests have labels ("marks"):

- `bigdata`: requires external depency to large files (i.e., full-size image files)
- `db`: requires external depdency to a mysql db
- `slow`: Test that may take several minutes or longer to complete.

Tests can be run via containers (which can take a long time to build the first time):

```bash
pytest starmap -m "not (db or slow of bigdata)"  # Faster tests
```

```bash
make test  # Should finish in under 1 minute.  Does fast tests without external depdencies.
make test_slow  # Could take ~10 minutes.  Does slower tests without external dependencies.
```

## Cloud Setup

### Cloud Buckets

The following three separate buckets are used to fully separate different types of data.

- Raw data: microscope data and experiment metadata
  - Write-only (no delete, no overwrite) by data acquisition
  - Read-only by data pipelines
- Processed data: intermediate data, qa plots, and final data products
  - Read-write by data pipelines
- Shared data: visualizations, possibly for sharing with collaborators
  - Write-only by data pipelines
  - World Readable, but restricted by IP address

### Cloud Functions

The following code is based on following the (instructions for connecting Cloud Functions to Cloud SQL instances)
[https://cloud.google.com/sql/docs/mysql/connect-functions#private-ip].

```
gcloud services enable vpcaccess.googleapis.com

gcloud compute networks vpc-access connectors create cloud-function-sql \
  --network default \
  --region us-central1 \
  --range 10.8.0.0/28
```

### IP Addresses

IP Addresses need to be created for the frontend and viewer. To reserve addresses or view the currently reserved
addresses, go to the [External IP addresses](https://console.cloud.google.com/networking/addresses/) page.

### CORS

NB: This may not be necessary with newer version of Neuroglancer.

It is important that the `viewer` address match what is in the [CORS file](viewer/cors-json-file.json).

Currently, neuroglancer only can view data stored in publicly readable objects. Whenever new data is created in
neuroglancer format (a "precomputed" cloud volume), the following should be run over the data, so that it can be viewed.
We will work to remove this restriction by making neuroglancer authentication-aware for precomputed volumes.

Additionally, due to browser security concerns when doing data fetches, we need to disable
[CORS](http://performantcode.com/web/do-you-really-know-cors) checking. Essentially, browsers have to be careful when
fetching data from `www.some-other-site.com` if you are visiting `www.what-i-want-to-view.com`. With this command, we
allow our server and development hosts to access the data from within a browser.

```bash
gsutil cors set viewer/cors-json-file.json gs://starmap-share
```

## Docker Containers

### Overview of Images

There are two images built for the system: a worker and a notebook.

- worker: Includes the starmap library and its dependencies, including dask installation. The worker is deployed by the
  DaskGateway as worker containers in a dask cluster.
- notebook: Includes a similar setup as the worker, plus a Jupyter installation and Dask Notebook extensions. The
  notebook is deployed by JupyterHub for each user.

The images are built in multuple layers, with each layer adapted from an open source project with small modifications.

- NVIDIA. The base for all images is derived from Ubuntu images, including nvidia libaries, CUDA, and CUDNN.
- Miniconda: Package manager. It is installed slightly differently between worker and notebook, because the installation
  is done via Dockerfiles derived from Miniconda itself (worker) and Jupyter (notebook). I do not know why Jupyter rolls
  its own.
- JupyterLab/Hub: notebook server, including separate servers and persistent disks for each user.
- Dask/Dask Notebook: Full dask installation, plus notebook extensions for notebook image
- Starmap: Full starmap libaries, plus dependencies. Of note are non-package-based dependencies like Google Cloud
  Command Line utilities and Terastitcher. Several python packages with C/C++ or GPU library dependencies are custom
  built.

### Creation of Images

Containers are released for the `starmap`, `dask_gpu_images`, `viewer` and `frontend` directories.

```bash
make build_base
make build_startmap
```

## Frontend

To launch the frontend. Be sure the service's `spec.loadBalancerIp` is set correctly to your external IP.

```bash
cd frontend
kubectl create -f deploy.yml
```
