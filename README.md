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

### Google Cloud APIs

Enable the following APIs. (Many are automatically enabled.)

- Cloud DNS
- Cloud Functions
- Cloud Monitoring
- Cloud Logging
- Cloud Resource Manager
- Cloud SQL Admin API
- Compute Engine
- Identity and Access Management (IAM)
- Kubernetes Engine
- Secret Manager
- Service Networking
- Stackdriver

### Service Accounts

- `starmap-done-file-monitor`
  - Secret Manager Secret Accessor
  - Storage Object Viewer
- `starmap-prod`
  - Storage Object Viewer on all three data buckets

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

### Secrets

Use the following to create common data and secrets to be used by all frontends and backends. Substitute the real
secrets into the `echo` commands. <strong>If this is the first time</strong> creating a secret substitute
`create --replication-policy=automatic` for `versions add`.

```bash
gcloud secrets versions add starmap-prod-key --data-file=/PATH/TO/KEY.json
echo -n "AWS_ACCESS_KEY_ID" | gcloud secrets versions add aws-access-key-id --data-file=-
echo -n "AWS_SECRET_ACCESS_KEY" | gcloud secrets versions add aws-secret-access-key --data-file=-
echo -n "DJ_HOST" | gcloud secrets versions add dj-host --data-file=-
echo -n "DJ_USER" | gcloud secrets versions add dj-user --data-file=-
echo -n "DJ_PASS" | gcloud secrets versions add dj-pass --data-file=-
echo -n "$(openssl rand -hex 32)" | gcloud secrets versions add jhub-token --data-file=-
```

For sign-in to the JupyterHub cluster via Stanford OAuth, one needs to follow instructions for getting a client id and
client secret similar the
[ZeroToJupyterHub Google Auth example](https://zero-to-jupyterhub.readthedocs.io/en/latest/administrator/authentication.html#full-example-of-google-oauth2).
You will need to be using a domain name for the hub and set the appropriate value for the `auth.google.callbackUrl` of
`jupyterhub.yml`.

```bash
echo -n "GOOGLE_CLIENT_ID" | gcloud secrets versions add google-client-id --data-file=-
echo -n "GOOGLE_CLIENT_SECRET" | gcloud secrets versions add google-client-secret --data-file=-
```

### Git Submodules

Make sure the neuroglancer code is checked out. Git [submodules](https://git-scm.com/book/en/v2/Git-Tools-Submodules)
are used.

```bash
git submodule init
git submodule update
```

### Environment

All code is written in python and development/testing can is done with virtual environments. The code requires
[python version 3.7](https://www.python.org/downloads/) to be installed, and uses
[pipenv](https://pipenv.kennethreitz.org/en/latest/) for managing dependencies and setting up your environment.

To setup your environment in a given directory:

```bash
cd <directory>
pipenv install -dev
pipenv shell
```

### Google Cloud

Google Cloud is used to run our processes. You need to install the [Google Cloud SDK](https://cloud.google.com/sdk/).
The application will be packaged using [Docker](https://www.docker.com/), so install it.

Setting up environmental variables will be helpful below.

```sh
gcloud config configurations create starmap
gcloud config set account <your-google-account>
gcloud config set project <starmap-project-id>
gcloud config set compute/zone us-central1-f
gcloud auth configure-docker  # Sets up connection between docker/gcloud
```

### Cloud MySQL

1. Create [Google MySQL](https://cloud.google.com/sql/docs/mysql/) instance
   - MySQL 5.7
   - us-central1-f (same region as data)
   - Whitelist ip addresses for public connection: Home/Farallon
1. Add MySQL user
   - Use command-line (creating from cloud console gives root priveleges)
   - user 'starmap-prod' can create any database starting with 'prod'
   - `CREATE USER 'starmap-prod'@'%' IDENTIFIED BY '<SECRET-PASSWORD>';`
   - `GRANT ALL PRIVILEGES ON`prod\_%`.* TO 'starmap-prod'@'%';`
   - user 'starmap-dev' can create any database starting with 'dev'
   - `CREATE USER 'starmap-dev'@'%' IDENTIFIED BY '<SECRET-PASSWORD>';`
   - `GRANT ALL PRIVILEGES ON`dev\_%`.* TO 'starmap-dev'@'%';`
1. Enable external IP to access from work/home.
   - Find the IP address (or IP address range) of any machines that will need access. To find your current machine's IP
     address, you can [use Google](https://www.google.com/search?q=what%27s+my+ip)
   - Enter IP addresses to `Connections` > `Connectivity` and select `Add network` under the `Public IP` section. Make
     sure to press the `Save` button.
1. Use private IP for intra-cluster communication
   - Go to `Connections` > `Connectivity` and setup a `Private IP`.
   - Add it to the [cluster/jupyterhub.yml](cluster/jupyterhub.yml) as the appropriate env var in singleuser.extraEnv

TODO: Setup SSL certificates and required secure connections.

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

## Main Cluster

Clusters are created via python. The [Dask Gateway](https://gateway.dask.org/) and
[Jupyterhub](https://zero-to-jupyterhub.readthedocs.io/en/latest/) workloads are managed via Helm. The rest of the
workloads are managed via `kubectl`.

Make sure to use helm version 3.

Add the dask and jupyterhub repositories (one time only):

```bash
helm repo add jupyterhub https://jupyterhub.github.io/helm-chart/
helm repo add dask-gateway https://dask.org/dask-gateway-helm-repo/
helm repo update
```

```bash
cd cluster
pipenv shell
```

Start the cluster with several node pools. Each node pool represents a different machine setup with a certain number of
cores, RAM, GPU, and disk. Need have credentials associted with the "Kubernetes Admin" and "Service Account User" Roles,
to start cluster. Note that this is not the account the cluster runs under.

```bash
# Setup the Google K8s Engine nodes
python gke_cluster.py --schema prod_20200806 --service_account_cred_file /path/to/file.json

# Configure the K8s cluster
./k8s_cluster.sh
```

Each namespace needs a different set of private information for credentialing, access, or secret tokens. The single
source of truth for this information is in the Google Secrets created above. The following script sets up Kubernetes
secrets for all of the namespaces.

```bash
./k8s_secrets.sh --schema prod_20200806
```

Launch the Dask and JupyterHub applications on the K8s cluster.

```bash
./k8s_apps.sh
```

## Frontend

To launch the frontend. Be sure the service's `spec.loadBalancerIp` is set correctly to your external IP.

```bash
cd frontend
kubectl create -f deploy.yml
```

## MySQL Database Init

To initialize the schema for the DataJoint databases, execute the following from the `starmap` directory. The DJ_HOST,
DJ_USER, DJ_PASS environmental variables will need to be set for the db connection.

```bash
cd starmap
pipenv shell
```

```bash
python starmap/db_create.py --schema=prod_20200806 --section=thin
python starmap/db_create.py --schema=prod_20200806 --section=thick
```

## Viewer Cluster

TODO: Move neuroglancer to this cluster.

The following commands setup the viewing cluster, which has the workers to do downsampling of cloud volumes for display.

Note that an Amazon SQS queue is setup to hold the downsampling tasks which the workers work on. It is located in the
D-Lab AWS sandbox account with this endpoint:

[https://sqs.us-west-1.amazonaws.com/533153483787/starmap-igneous]

```bash
cd downsample
pipenv shell
# pipenv install --dev  # One time
python cluster.py \
  --service_account_cred_file=PATH/TO/KEY.json \
  --create_cluster \
  --pools MANAGER DOWNSAMPLE
```

```bash
kubectl create namespace downsample

# This file below must be called `google-secret.json`!
kubectl create secret generic secrets \
  --namespace=downsample \
  --from-file=key.json=PATH/google-secret.json

# TODO: Use same env file used above!
kubectl create secret generic aws-secrets \
  --namespace=downsample \
  --from-literal="AWS_ACCESS_KEY_ID=XXXXX" \
  --from-literal="AWS_SECRET_ACCESS_KEY=YYYYYY"

kubectl create -f deploy.yml
```

## Development

If the `starmap` dependencies are updated/upgraded, the [python setup](starmap/setup.py) file should be updated. If the
developer dependencies are updated, they should be added to the [Pipfile](starmap/Pipfile) in the `[dev]` section. After
dependencies are changed, or you want to pick up the most recent versions of all the dependencies, run the following
command to update the [lockfile](starmap/Pipfile.lock) and [requirements file](starmap/requirements.txt) files:

```bash
cd starmap
./upgrade_deps.sh
```

## Tools Used

### Dask

The [Dask](https://dask.org/) library is create for scalable analysis of large multi-dimensional arrays, integrating
well with numpy, pandas, and scikit-learn. Dask allows analysis of data to seemlessly scale between a single core (small
data), a multi-core machine (medium data), or a cluster of machines (large data).

### DataJoint

The [DataJoint](https://datajoint.io/) platform defines a pipeline, as a collection of steps arranged in a graph defined
by a database schema: database tables are nodes, and foreign keys are directed edges. The deployed workers are
stateless: cluster machines greedily consume outstanding work by asking the database for a chunk of computation to
perform. Intermediate and output data are stored in the database, maintaining a coherent picture of all parameters and
processing steps that occur.

### Neuroglancer

The [Neuroglancer](https://github.com/google/neuroglancer) project is used to view data created in StarMap pipelines.
The neuroglancer repo is cloned and built into a Docker container for deployment.
