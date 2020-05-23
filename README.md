# STARmap

STARmap processing pipeline for at-scale data.

## Viewer

```bash
docker-compose build viewer

docker-compose push viewer

gcloud compute instances create-with-container \
    starmap-viewer \
    --container-image=gcr.io/starmap-251322/viewer:v0.0.1 \
    --machine-type=n1-standard-1 \
    --tags=http-server,https-server \
    --network-interface=address=35.188.6.163
```

--
## Most things below are out-dated.  It is slowly being updated with time.

## Overview

### Pipeline

The [DataJoint](https://datajoint.io/) platform defines a pipeline, as
a collection of steps arranged in a graph defined by a database
schema: database tables are nodes, and foreign keys are directed
edges.  Processing is done by a [Managed Instance
Group](https://cloud.google.com/compute/docs/instance-groups/), which
provides a scalable way to process data in parallel.  The deployed
scripts are stateless: cluster machines greedily consume outstanding
work by asking the database for a chunk of computation to perform.
Intermediate and output data are stored in the database, maintaining a
coherent picture of all parameters and processing steps that occur.


### Data Viewer

The [Neuroglancer](https://github.com/google/neuroglancer) project is
used to view data created in StarMap pipelines.  The neuroglancer repo
is cloned and built into a Docker container for deployment.



## Basic Setup

### Code

Make sure the neuroglancer code is checked out.  Git
[submodules](https://git-scm.com/book/en/v2/Git-Tools-Submodules) are used.

```bash
git submodule init
git submodule update
```


### Environment

All code is written in python and can be easily run using virtual environments.  The code requires
[python version 3.6](https://www.python.org/downloads/) to be installed, and uses
[pipenv](https://pipenv.kennethreitz.org/en/latest/) for managing dependencies and setting up your
environment.

To setup your environment, including the `starmap` package from the local repo in an editable state:

```sh
pipenv shell
pipenv install -dev
```

### Google Cloud

Google Cloud is used to run our processes.  You need to install
the [Google Cloud SDK](https://cloud.google.com/sdk/).  The
application will be packaged using [Docker](https://www.docker.com/),
so install it.

Setting up environmental variables will be helpful below.

```sh
export PROJECT_ID=starmap-251322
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

## Build

Build the image with the commands below.

```bash
docker-compose build --pull
docker-compose push
```

You can safely ignore warnings about asset size limits, or
any of the following.
- Missiong optional dependency on `fsevents`: these are special for MacOS environements (the build uses Linux)
- Missing peer dependendency on `webpack`: we are not using webpack for serving
- DeprecationWarning: these are not a problem now, but may need fixing at a future date.

## One-time Configuration

### IP Addresses
IP Addresses need to be created for the `frontend` and `viewer` services.  To reserve
addresses or view the currently reserved addresses, go to the [External IP addresses]
(https://console.cloud.google.com/networking/addresses/) page.

It is important that the `viewer` address match what is in the [CORS
file](viewer/cors-json-file.json).

### Database

First, setup a MySQL v5.7 database, either
[locally](https://dev.mysql.com/doc/mysql-getting-started/en/) or on
[Google Cloud](https://cloud.google.com/sql/docs/mysql/).

With Google Cloud SQL, you will need to enable connections to the
external IP in order to access the device.  You will want to find out
the IP address (or IP address range) of any machines that will need
access.  To find your current machine's IP address, you can [use
Google](https://www.google.com/search?q=what%27s+my+ip) To enter IP
addresses, to `Connections` > `Connectivity` and select `Add network`
under the `Public IP` section.  Make sure to press the `Save` button.

Also with Google Cloud SQL, access from Google resources will
be necessary.  This is accomplished by created a private IP that
can be used internal to Google's network.
Go to `Connections` > `Connectivity` and setup a `Private IP`.
It will take a few moments for the machine to be updated and
ready.

TODO: Setup SSL certificates and required secure connections.

In your new server, ceate a dev user and grant them privileges to
create development databases, which we denote with a `dev_` prefix.

```sql
CREATE USER 'starmap-dev'@'%' IDENTIFIED BY '<elided>';
GRANT ALL PRIVILEGES ON `dev\_%`.* TO 'starmap-dev'@'%';
```

### Environments

Create an env-file with the environmental variables needed for
accessing the DataJoint database: `DJ_HOST` is the exteral IP address
assigned to the database created above.  The `DJ_USER` and `DJ_PASS`
variables should correspond to the user created and granted
permissions.

Using the env-file, create an template for the workers that
will process the data.  This specifies the kind of machine to use, the
disk size, etc.  It does *not* actually start the machines (see the
[Run](#Run) section below.)

### Pipeline Environment

To setup the pipeline tables the first time, use a command like one
of the following.  It will insert information about the environment
you are running in.

Example of setting up environment for local testing:

```bash
python starmap/datajoint/setup_env.py \
    --worker_tmp_dir=/work \
    --output_data_dir=/mnt/ssd/data \
    --viewer_ip=http://localhost:8080
```

Setting up environment for cloud development:

```bash
python starmap/datajoint/setup_env.py \
    --worker_tmp_dir=/work \
    --output_data_dir=gs://starmap-dev/data/processed \
    --viewer_ip=http://34.70.88.164
```

### Cloud Instance Templates

Create a template for the workers.  The large bootdisk is to temporarily hold large
datasets during processing.

```bash
gcloud compute instance-templates create-with-container starmap-dev-cpu-standard-32 \
    --container-image=gcr.io/starmap-251322/starmap:v1 \
    --service-account=starmap-dev@starmap-251322.iam.gserviceaccount.com \
    --scopes=storage-full,sql-admin \
    --boot-disk-size=1TB \
    --machine-type=n1-standard-32 \
    --tags=worker \
    --container-env-file=envs/internal_dev.env

# TODO: Still working to setup GPUs.  Have to get NDVIDIA drivers installed.
#    --accelerator type=nvidia-tesla-k80 \
```

Create a template for the frontend server.  The large boot disk is to handle the large
image for the frontend.  TODO: Optimize frontend image to be smaller.
```bash
gcloud compute instance-templates create-with-container frontend-dev \
    --container-image=gcr.io/starmap-251322/frontend:v1 \
    --service-account=starmap-dev@starmap-251322.iam.gserviceaccount.com \
    --scopes=storage-full,sql-admin \
    --boot-disk-size=200GB \
    --tags=http-server \
    --address=35.223.53.39 \
    --container-env-file=envs/internal_dev.env
```

And lastly, create a template for the data viewer.  The viewer does not need
any special account/scope access, and does not need the env-file.

```bash
gcloud compute instance-templates create-with-container viewer \
    --container-image=gcr.io/starmap-251322/viewer:v1 \
    --tags=http-server \
    --address=34.70.88.164
```

Setup a firewall rule that any server tagged with `http-server` will be allowed
to serve web traffic.

```bash
gcloud compute firewall-rules create allow-http \
    --allow=tcp:80 \
    --target-tags=http-server
```

## Run

Start the worker cluster using the types of machines defined above.

```bash
gcloud compute instance-groups managed create starmap-dev-cpu-standard-32 \
    --template=starmap-dev-cpu-standard-32 \
    --size=1

gcloud compute instance-groups managed set-autoscaling starmap-dev-cpu-standard-32 \
    --min-num-replicas=1 \
    --max-num-replicas=20 \
    --target-cpu-utilization 0.3
```

Start the frontend.
(We need to specify address, though not sure why -- it is specified in the template.)

```bash
gcloud compute instances create frontend-dev \
    --source-instance-template=frontend-dev \
    --address=35.223.53.39
```

Start the data viewer.
(We need to specify address, though not sure why -- it is specified in the template.)

```bash
gcloud compute instances create viewer \
    --source-instance-template=viewer \
    --address=34.70.88.164
```

## Sample data

To see if the pipeline is running, you can load an intial thick section
data sample.

```bash
python starmap/datajoint/pipeline_thick_load_testdata.py \
    --collection_name=20190826OFC1 \
    --collection_description='Thick section test sample' \
    --num_rounds=2 --num_fovs=36
```

TODO: Show how to verify that the pipeline is running:

- frontend
- viewing logs
- checking the database


## Data Viewer Caveats

Currently, neuroglancer only can view data stored in publicly readable objects.  Whenever
new data is created in neuroglancer format (a "precomputed" cloud volume), the following
should be run over the data, so that it can be viewed.  We will work to remove this
restriction by making neuroglancer authentication-aware for precomputed volumes.

```bash
gsutil -mq acl set -r public-read gs://starmap-dev/data/processed
```

Additionally, due to browser security concerns when doing data fetches, we need to disable
[CORS](http://performantcode.com/web/do-you-really-know-cors) checking.  Essentially,
browsers have to be careful when fetching data from `www.some-other-site.com` if you
are visiting `www.what-i-want-to-view.com`.  With this command, we allow our server
and development hosts to access the data from within a browser.

```bash
gsutil cors set cors-json-file.json gs://starmap-dev
```


## How to run the notebook server directly.

```bash
docker run \
   -p 8888:8888 \
   -p 8787:8787 \
   -v /media/ssd/data:/media/ssd/data \
   --device /dev/nvidia0 \
   --device /dev/nvidiactl \
   --device /dev/nvidia-uvm \
   -it \
   gcr.io/starmap-251322/starmap_notebook:v1

```


## Other pipeline options


- [standalone](starmap/starmap/standalone): The pipeline is defined as a single script that can process one or more
  entire fields of view. In order to scale, a compute cluster needs to be created and managed
  separately. A large dataset can be embarassingly parallelized by deploying the script on each
  cluster machine and assigning  each machine a subset of all the fields of view.

- [apache_beam](starmap/starmap/apache_beam): With [Apache Beam](https://beam.apache.org/), The pipeline is designed
  as a set of steps that are programmatically chained together to process a single field of fiew.
  Scaling is built-in and accomplished by changing a command-line flag to point the processing to
  the [DataFlow](https://cloud.google.com/dataflow/) service, which is a cluster created and managed
  automagically (a big plus!). Multiple fields of view can be processed simultaneously, as the
  framework will schedule all the steps optimally (handling sharding, merging, and load balancing).
  **Note that DataFlow does not currently support GPUs** for cluster machines.  To use GPUs, cluster
  management needs to be more hands on, likely using a
  [DataProc](https://cloud.google.com/dataproc/) cluster with Beam's [Apache
  Flink](https://flink.apache.org/) runner (not tested yet).

- Airflow -- still needs investigation
