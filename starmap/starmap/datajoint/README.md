# DataJoint pipeline

This directory shows an example of running the STARmap pipeline using the
[DataJoint](https://datajoint.io/) framework.  Similar to the [beam directory](../apache_beam),
the processing is broken into separate steps.  The difference is that the dependencies
are encoded via a database schema, rather than programatically.  This allows for very
nice recording of data provenance and easy data & pipeline sharing.

## Local execution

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
python starmap/datajoint/load_data.py --param_file=starmap/params/example_params.yaml
```

The next step is to run the data pipeline.  The pipeline will ask the database for unprocessed
data, and work on each new chunk it gets.

```sh
python starmap/datajoint/run.py
```

## Cluster execution

To deploy a pipeline on a cluster, several steps are necessary to package the
code, setup credentials, configure a database connection, etc.

### Database

A Cloud SQL database has already been created called `starmap-datajoint`, on which
you can create test databases.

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

## STARTING OVER

export STARMAP_DTAG=gcr.io/starmap-251322/starmap:v1
docker build -t ${STARMAP_DTAG} .
docker push -t ${STARMAP_DTAG}

```bash
gcloud compute instance-templates create-with-container starmap-cpu \
    --container-image=${STARMAP_DTAG} \
    --tags worker \
    --service-account=starmap-dev@starmap-251322.iam.gserviceaccount.com \
    --scopes=storage-full,sql-admin \
    --container-env-file=env/worker.env \
    --boot-disk-size=100GB \
    --machine-type=n1-standard-16

#    --accelerator type=nvidia-tesla-k80 \
```
