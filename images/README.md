# Setup

## IP Addresses

IP Addresses need to be created for several services.  To reserve
addresses or view the currently reserved addresses, go to the [External IP addresses]
(https://console.cloud.google.com/networking/addresses/) page.

## CORS

It is important that the `viewer` address match what is in the [CORS
file](viewer/cors-json-file.json).

Currently, neuroglancer only can view data stored in publicly readable objects.  Whenever
new data is created in neuroglancer format (a "precomputed" cloud volume), the following
should be run over the data, so that it can be viewed.  We will work to remove this
restriction by making neuroglancer authentication-aware for precomputed volumes.

Additionally, due to browser security concerns when doing data fetches, we need to disable
[CORS](http://performantcode.com/web/do-you-really-know-cors) checking.  Essentially,
browsers have to be careful when fetching data from `www.some-other-site.com` if you
are visiting `www.what-i-want-to-view.com`.  With this command, we allow our server
and development hosts to access the data from within a browser.

```bash
gsutil cors set viewer/cors-json-file.json gs://starmap-share
```

## Cloud MySQL

1. Create Google MySQL instance
    - MySQL 5.7
    - us-central-1c (same region as data)
    - Whitelist ip addresses for public connection: Home/Farallon
1. Add MySQL user
    - Use command-line (creating from cloud console gives root priveleges)
    - user 'starmap-prod' can create any database starting with 'prod'
    - `CREATE USER 'starmap-prod'@'%' IDENTIFIED BY '<SECRET-PASSWORD>';`
    - ``GRANT ALL PRIVILEGES ON `prod\_%`.* TO 'starmap-prod'@'%';``
    - user 'starmap-dev' can create any database starting with 'dev'
    - `CREATE USER 'starmap-dev'@'%' IDENTIFIED BY '<SECRET-PASSWORD>';`
    - ``GRANT ALL PRIVILEGES ON `dev\_%`.* TO 'starmap-dev'@'%';``
1. Add the allowed IP addresses that can connect (home IP, work IP)
1. Setup with a private IP and add it to the cloud_jub_config.yaml as the appropriate
   env var in singleuser.extraEnv

## Images

### Overview of Images

There are two images built for the system: a worker and a notebook.

- worker: Includes the starmap library and its dependencies, including dask installation.
  The worker is deployed by the DaskGateway as worker containers in a dask cluster.
- notebook: Includes a similar setup as the worker, plus a Jupyter installation and Dask
  Notebook extensions.  The notebook is deployed by JupyterHub for each user.

The images are built in multuple layers, with each layer adapted from an open
source project with small modifications.

- NVIDIA.  The base for all images is derived from Ubuntu images, including nvidia libaries,
  CUDA, and CUDNN.
- Miniconda:  Package manager.  It is installed slightly differently between worker and notebook,
  because the installation is done via Dockerfiles derived from Miniconda itself (worker) and
  Jupyter (notebook).  I do not know why Jupyter rolls its own.
- JupyterLab/Hub: notebook server, including separate servers and persistent disks for each user.
- Dask/Dask Notebook: Full dask installation, plus notebook extensions for notebook image
- Starmap: Full starmap libaries, plus dependencies.  Of note are non-package-based dependencies
  like Google Cloud Command Line utilities and Terastitcher.  Several python packages with C/C++ or
  GPU library dependencies are custom built.

### Creation of Images

Update and check in `version_starmap.txt`, have a clean client (except any needed secrets).  The following
will create, tag (twice: with git commit hash and with version), and push the versioned images.

```bash
cd STARmap
./release_starmap.sh
```

### Jupyterhub and Dask Cluster

Need have credentials associted with the "Kubernetes Admin" and "Service Account User" Roles, to start cluster.
Note that this is not the account the cluster runs under.

```bash
python cloud_cluster.py \
  --service_account_cred_file=... \
  --create_cluster \
  --pools MANAGER USER_SMALL USER_LARGE USER_LARGE_GPU DASK_WORKER DASK_WORKER_IO DASK_WORKER_GPU DASK_WORKER_STITCH
```

Need to store a secret on the cluster with the starmap-{prod,dev} service account credentials.

```bash
kubectl create secret --namespace=jupyterhub generic starmap-prod-key --from-file=key.json=PATH-TO-KEY-FILE.json
kubectl create secret --namespace=dask-gateway generic aws-secrets \
  --from-literal="AWS_ACCESS_KEY_ID=XXXXX" \
  --from-literal="AWS_SECRET_ACCESS_KEY=YYYYYY"

# File .env.frontend should contain: DJ_HOST, DJ_USER, DJ_PASS, SECRET_KEY, STARMAP_DB_PREFIX,
# STARMAP_VIEWER
kubectl create secret --namespace=starmap generic frontend-secrets --from-env-file=../frontend/.env
```

Setup a static IP, and add it to the cloud_jhub_config.yaml in proxy.service.loadBalancerIP

Make sure to use helm version 3.

```bash
helm repo add jupyterhub https://jupyterhub.github.io/helm-chart/
helm repo add dask-gateway https://dask.org/dask-gateway-helm-repo/
helm repo update
```

```bash
helm upgrade \
  --namespace dask-gateway \
  --install dask-gateway dask-gateway/dask-gateway \
  --version 0.7.1 \
  --values cloud_dg_config.yml
```

Update values in the [jupyterhub config file](./cloud_jhub_config.yml):

Changes whenever Dask Gatway cluster restarted

- `STARMAP_DASK_GATEWAY`: from `traefik-dask-gateway` in the "Services & Ingress" tab of "Kubernetes Engine"

Secrets that should not be in source control.

- `proxy.secretToken`: random string
- `auth.dummy.password`: common password for all users
- `singleuser.extraEnv.AWS_ACCESS_KEY_ID`: same as in the `aws-secrets` above
- `singleuser.extraEnv.AWS_SECRET_ACCESS_KEY`: same as in the `aws-secrets` above
- `singleuser.extraEnv.DJ_PASS`: password to the database


```bash
helm upgrade \
    --namespace jupyterhub \
    --install jupyterhub jupyterhub/jupyterhub  \
    --version 0.9.0 \
    --values cloud_jhub_config.yml
```



### Viewer Cluster

TODO: Move neuroglancer to this cluster.

The following commands setup the viewing cluster, which has the workers to do downsampling
of cloud volumes for display.

Note that an Amazon SQS queue is setup to hold the downsampling tasks which the workers
work on. It is located in the D-Lab AWS sandbox account with this endpoint:

https://sqs.us-west-1.amazonaws.com/533153483787/starmap-igneous

```bash
# NOTE: this is in the us-west region.
python cluster_mgr.py \
  --service_account_cred_file=PATH/TO/KEY.json \
  --create_cluster \
  --zone=us-west1-a \
  --cluster_name=starmap-viewer \
  --pools=downsample manager
```

The file below must be called google-secrets!

```bash
kubectl create namespace downsample

kubectl create secret generic secrets \
  --namespace=downsample \
  --from-file=key.json=PATH/google-secrets.json

kubectl create secret generic aws-secrets \
  --namespace=downsample \
  --from-literal="AWS_ACCESS_KEY_ID=XXXXX" \
  --from-literal="AWS_SECRET_ACCESS_KEY=YYYYYY"


# NOTE: fill in secrets
kubectl create -f downsample.yaml
```
