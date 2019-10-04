# DataJoint pipeline

This directory shows an example of running the STARmap pipeline using the
[DataJoint](https://datajoint.io/) framework.  Similar to the [beam directory](../apache_beam),
the processing is broken into separate steps.  The difference is that the dependencies
are encoded via a database schema, rather than programatically.  This allows for very
nice recording of data provenance and easy data & pipeline sharing.

Install dependencies.

```sh
cd deps
pipenv install
pipenv shell
cd ../app
```

## Local execution

Install dependencies.

```sh
cd deps
pipenv install
pipenv shell
cd ../app
```

You also need to setup a [MySQL database](https://dev.mysql.com/doc/mysql-getting-started/en/)
(or a MariaDB).  Once your DB is setup, create a user and grant them privileges to
create development databases, which we denote with a `dev_` prefix.

```sql
CREATE USER 'starmap-dev'@'%' IDENTIFIED BY '<elided>';
GRANT ALL PRIVILEGES ON `dev\_%`.* TO 'starmap-dev'@'%';
```

The simplest way to pass in your DB location to the script is via environmental variables, like
the following:

```sh
export DJ_USER='starmap-dev'
export DJ_PASSWORD='<elided>'
```

If your database is on another host or uses a different port, you will need to indicate that:

```sh
# Optional, if not on a local standard setup (host=localhost port=3306)
export DJ_HOST='<hostname>'
export DJ_PORT=<port>
```

To run a pipeline, you need to first load in the initial data to the database.  This is the
information about which microscope image file is which round of processing, and which psf image file
belongs to which channel.

To load the data:

```sh
python load_data.py --param_file=../../params/example_params.yaml
```

The next step is to run the data pipeline.  The pipeline will ask the database for unprocessed
data, and work on each new chunk it gets.

## Cluster execution

To deploy a pipeline on a cluster, several steps are necessary to package the
code, setup credentials, configure a database connection, etc.

### Necessary tools

We will use the Google Cloud to run our processes.  You need to first install the
[Google Cloud SDK](https://cloud.google.com/sdk/).

The application will be packaged using [Docker](https://www.docker.com/), so first make sure
to install it.

Setting up environmental variables will be helpful below.  Make sure to bump
up the version on the `DOCKER_TAG` variable when working with successive versions.

```sh
export PROJECT_ID=starmap-251322
export TAG=${USER}-pipeline
export DOCKER_TAG=gcr.io/${PROJECT_ID}/${TAG}:v1
export REGION=us-central-1  # Cheap region
export ZONE=us-central-1a  # Zone with GPUs
export DATABASE_NAME=starmap-datajoint
```

### Google Cloud Setup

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

### Database

A Cloud SQL database has already been created called `starmap-datajoint`, which is in
the environmental variable `DATABASE_NAME`.

### Credentials

TODO: Package credentials for simpler deployment.

There have been pre-created service accounts for use in this pipeline.  A service account is a
non-person Google Account that can access specific resources.  The pipeline needs access to two
resources, and we create two separate accounts, each of which can access one resource:

1. `datajoint-gcs-dev` has access to Google Cloud Storage (GCS) so we can read/write data to the
   development storage bucket.
1. `datajoint-cloudsql` has access to Cloud SQL, which is used to store the pipline configuration,
   pipeline progress, and non-bulk data.  Note that both `dev` and `prod` pipelines will write to
   the same CloudSQL instance, but will use different databases in that instance.

**You will need to download keys for each service account**, and
use them below.  Go to "IAM & admin" > "Service Accounts", choose a service
account, select "+ CREATE KEY", and download a JSON formatted key.  Do
this for both accounts.

### Packaging Code

Build the Docker image of the the Pipeline.  Also push the image to the
cloud so that we can create clusters using it.  The actual details of
the image are in the [Dockerfile](Dockerfile).

```sh
# In the main directory with the Dockerfile, build the package and upload it to the Google Registry.
docker build -t ${DOCKER_TAG} .
docker push ${DOCKER_TAG}
```

### Cluster Creation

Our deployment uses [Kubernetes](https://kubernetes.io/) to manage our cluster and run our
applications using the Docker container created in the previous step.  We deploy using [Google
Kubernetes Engine](https://cloud.google.com/kubernetes-engine/), though everything should work
similarly on other cluster solutions (e.g. EC2, Sherlock) that can deploy Kubernetes.

Depending on your GPU needs, you may need to increase our current quota of GPUs:

- In the project, go to "IAM & Admin" > "Quotas"
- Set "Metrics" to None and search for GPUs
- Use "Location" to restrict to your zone/cluster

To bring up the cluster:

```sh
gcloud container clusters create ${TAG}-cluster \
    --enable-ip-alias \
    --num-nodes=4 \
    --machine-type=n1-highmem-2

# If you need GPUs, add the following flag:
#     --accelerator type=nvidia-tesla-k80,count=1

# For large deployments, using preemptible machines saves a lot of money.
# For testing, you should not set this flag, as it will cause your machines
# to be constantly rebooted.
#    --preemptible
```

If you've setup your cluster with GPUs, run the following to load the GPU drivers.

```sh
kubectl apply -f https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/stable/nvidia-driver-installer/cos/daemonset-preloaded.yaml
```

### Cluster Credentials

Kubernetes provides
[Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
to make credentials accessible to all machines in the cluster.  Run
the following commands to create those secrets.  The first two commands
require the JSON keyfiles you downloaded, while the third command
is for the login you created for the database.

```sh
kubectl create secret generic datajoint-gcs-credentials \
    --from-file=credentials.json=<keyfile>.json

kubectl create secret generic datajoint-cloudsql-credentials \
    --from-file=credentials.json=<keyfile>.json

kubectl create secret generic datajoint-db-login \
    --from-literal username=starmap-dev \
    --from-literal password=<elided>
```

Finally, we deploy our code (and the CloudSQL proxy) to the cluster.
It should automatically start running our pipeline.  Each worker will
connect to the database and begin looking for work to do.  To process data,
we simply need to load the relevant references to incoming data into the
database.

### Deploy the pipeline

To run the pipeline, use the following.  Note that if you updated the version number
on the DOCKER_TAG, you will need to update the script.

```sh
kubectl apply -f deploy/docker-compose.yaml
```

To scale the number of workers, simply increase the number of replicas:

```sh
kubectl scale deployment ${TAG} --replicas=10
```

Do not forget to teardown the cluster when you are done:

```sh
gcloud container clusters delete ${TAG}-cluster
```
