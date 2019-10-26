# STARmap

STARmap processing pipeline for at-scale data.

The pipeline can be executed on 3 different runners, each with its own pros and cons.  The shared
processing libraries are in the [common](starmap/common) subdirectory, while each runner is in its own
subdirectory.

- [standalone](starmap/standalone): The pipeline is defined as a single script that can process one or more
  entire fields of view. In order to scale, a compute cluster needs to be created and managed
  separately. A large dataset can be embarassingly parallelized by deploying the script on each
  cluster machine and assigning  each machine a subset of all the fields of view.

- [apache_beam](starmap/apache_beam): With [Apache Beam](https://beam.apache.org/), The pipeline is designed
  as a set of steps that are programmatically chained together to process a single field of fiew.
  Scaling is built-in and accomplished by changing a command-line flag to point the processing to
  the [DataFlow](https://cloud.google.com/dataflow/) service, which is a cluster created and managed
  automagically (a big plus!). Multiple fields of view can be processed simultaneously, as the
  framework will schedule all the steps optimally (handling sharding, merging, and load balancing).
  **Note that DataFlow does not currently support GPUs** for cluster machines.  To use GPUs, cluster
  management needs to be more hands on, likely using a
  [DataProc](https://cloud.google.com/dataproc/) cluster with Beam's [Apache
  Flink](https://flink.apache.org/) runner (not tested yet).

- [datajoint](starmap/datajoint): The [DataJoint](https://datajoint.io/) platform defines a pipeline, like
  Apache Beam, as a collection of steps arranged in a graph, this time defined by a database schema:
  database tables are nodes, and foreign keys are directed edges.  Like StandAlone mode, scaling
  needs to be done by providing an independently managed cluster.  This cluster is smarter than in
  stand-alone, and the deployed scripts are stateless: cluster machines greedily consume outstanding
  work by asking the database for a chunk of computation to perform.  Intermediate and output data
  are stored in the database, maintaining a coherent picture of all parameters and processing steps
  that occur (a big plus!).

## Basic Setup

All code is written in python and can be easily run using virtual environments.  The code requires
[python version 3.7](https://www.python.org/downloads/) to be installed, and uses
[pipenv](https://pipenv.kennethreitz.org/en/latest/) for managing dependencies and setting up your
environment.

To setup your environment, including the `starmap` package from the local repo in an editable state:

```sh
pipenv shell
pipenv install -dev
```

## Cloud Setup

Google Cloud is used to run our processes.  You need to install
the [Google Cloud SDK](https://cloud.google.com/sdk/).  The
application will be packaged using [Docker](https://www.docker.com/),
so install it.

Setting up environmental variables will be helpful below.  Make sure to bump
up the version on the `DOCKER_TAG` variable when working with successive versions.

```sh
export PROJECT_ID=starmap-251322
export CONTAINER_NAME=starmap
export DOCKER_TAG=gcr.io/${PROJECT_ID}/${CONTAINER_NAME}:v1
export REGION=us-central-1  # Cheap region
export ZONE=us-central-1c  # Zone with K80 GPUs that seem available
```

It is handy to setup your gcloud environment with variables command that will
be used across all your commands for authentication, billing, and job placement.

```sh
gcloud config configurations create starmap-dev
gcloud config set account <your-google-account>
gcloud config set project ${PROJECT_ID}
gcloud config set compute/zone ${ZONE}
gcloud auth configure-docker  # Sets up connection between docker/gcloud
```

If you switch to another enviornment, you can always switch back with:

```sh
gcloud config configurations activate starmap-dev
```

Build the Docker image of the the Pipeline and push it to the cloud.  This
image will be based on the current state of your repository.

```sh
# Build the package and upload it to the Google Registry.
docker build -t ${DOCKER_TAG} .
docker push ${DOCKER_TAG}
```

```sh
# Start cluster of nodes
gcloud container clusters create starmap-cluster \
    --service-account=starmap-dev@starmap-251322.iam.gserviceaccount.com \
    --scopes=storage-full \
    --num-nodes 1 \
    --machine-type=n1-highmem-4 \
    --accelerator type=nvidia-tesla-k80

# Add nvidia drivers
kubectl apply -f https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/nvidia-driver-installer/cos/daemonset-preloaded.yaml

# Check that the nvidia drivers are installed (everything Running)
kubectl get pods -n kube-system

# Test out the container directly from command line
kubectl run starmap \
    --image=${DOCKER_TAG} \
    --limits="nvidia.com/gpu=1" \
    --rm -it -- /bin/bash
```

## STARTING OVER

```bash
export STARMAP_DTAG=gcr.io/starmap-251322/starmap:v1
docker build -t ${STARMAP_DTAG} .
docker push ${STARMAP_DTAG}

```bash
gcloud compute instance-templates create-with-container starmap-cpu-standard-4 \
    --container-image=${STARMAP_DTAG} \
    --tags worker \
    --service-account=starmap-dev@starmap-251322.iam.gserviceaccount.com \
    --scopes=storage-full,sql-admin \
    --container-env-file=../env/worker.env \
    --boot-disk-size=100GB \
    --machine-type=n1-standard-4

#    --accelerator type=nvidia-tesla-k80 \
```
