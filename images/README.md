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

```bash
# Eventually this goes away with the read-only bucket gs://starmap-share
gsutil -mq acl set -r public-read gs://starmap-processing/data/*/*viz*
```

Additionally, due to browser security concerns when doing data fetches, we need to disable
[CORS](http://performantcode.com/web/do-you-really-know-cors) checking.  Essentially,
browsers have to be careful when fetching data from `www.some-other-site.com` if you
are visiting `www.what-i-want-to-view.com`.  With this command, we allow our server
and development hosts to access the data from within a browser.

```bash
# Eventually this gets applied only to gs://starmap-share
gsutil cors set cors-json-file.json gs://starmap-processing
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

There are two base images, containing GPU, Dask and Jupyter, which should be created first.  These
will only change when new features in those packages are released.  The worker and notebook images
contain the starmap code.

### Development / Local

Development images contain just dependencies, and do not contain the starmap code itself.  The
starmap code is to be mounted externally, so it can be updated during development.

The `localhost` repository is run inside microk8s, which allows testing on a local kubernetes cluster.

```bash
# From top-level STARmap directory.
docker tag gcr.io/starmap-251322/starmap_worker:vX.Y.Z localhost:32000/starmap_worker:vX.Y.Z
docker tag gcr.io/starmap-251322/starmap_notebook:vX.Y.Z localhost:32000/starmap_notebook:vX.Y.Z
```

### Production / Cloud

## Cloud Cluster

Need have credentials associted with the "Kubernetes Admin" and "Service Account User" Roles, to start cluster.
Note that this is not the account the cluster runs under.

```bash
python cloud_cluster.py --service_account_cred_file=...
```

Create the namespace for jupyterhub workloads

```bash
kubectl create namespace jupyterhub
kubectl create namespace dask-gateway
```

Need to store a secret on the cluster with the starmap-{prod,dev} service account credentials.

```bash
kubectl create secret --namespace=jupyterhub generic starmap-prod-key --from-file=key.json=PATH-TO-KEY-FILE.json
```

Setup a static IP, and add it to the cloud_jhub_config.yaml in proxy.service.loadBalancerIP

Ignore the secret creation: it does not work to have secrets as env vars in jhub [(yet)](https://github.com/jupyterhub/zero-to-jupyterhub-k8s/issues/1103)

```bash
##$ cat starmap_prod_db.txt
##db_host=aaa.bbb.ccc.ddd
##db_user=starmap-prod
##db_pass=sekrit
##kubectl create secret generic starmap-prod-db --from-env-file=starmap_prod_db.txt
```

```bash
##$ cat starmap_cloud_config.txt
##processed_data_path=gs://starmap-processing/data
##viewer=http://35.188.6.163
##kubectl create secret generic starmap-cloud-config --from-env-file=starmap_cloud_config.txt
```

Make sure to use helm version 3.

```bash
helm repo add jupyterhub https://jupyterhub.github.io/helm-chart/
helm repo add dask-gateway https://dask.org/dask-gateway-helm-repo/
helm repo update
```

```bash
helm upgrade \
    --namespace jupyterhub \
    --install jupyterhub jupyterhub/jupyterhub  \
    --version 0.9.0 \
    --values cloud_jhub_config.yml \
    --set-string proxy.secretToken=$(openssl rand -hex 32) \
    --set-string auth.dummy.password=<hubpwd> \
    --set-string "singleuser.extraEnv.STARMAP_DB_PASS=<dbpass>"
```

```bash
helm upgrade \
  --namespace dask-gateway \
  --install dask-gateway dask-gateway/dask-gateway \
  --version 0.7.1 \
  --values cloud_dg_config.yml
```

### Igneous

Must be called google-secrets!

```bash
kubectl create secret generic secrets --from-file=key.json=PATH/google-secrets.json
```

## Local Cluster

### Setup microkubernetes (microk8s)

[https://microk8s.io/](https://microk8s.io/)

Install a specific stable version on the classic confinement.  Classic confinement is not a strict
sna[] confinement, as a Kubernetes node has access to the system (by design).

```bash
sudo snap install microk8s --classic --channel=1.18/stable
sudo microk8s status --wait-ready
```

For ease of use, add your username to the group, and make the `~/.kube` directory editable by your username.
You will need to logout and log back in for the group change to take effect.

```bash
sudo usermod -a -G microk8s $USER
sudo chown -f -R $USER ~/.kube
```

Enable add-ons that will be needed:

- dashboard: Automatically setup the Kubernetes dashboard, a nice graphical way to monitoring the cluster.
- dns: Name resolution services for the cluster.  Needed (i.e. automatically installed) by other add-ons.
- gpu: Enables NVIDIA support -- only necessary if your computer has a GPU and you want to run workloads on the GPU.
- helm3: Installs the Helm 3 package manager for configuring the cluster.
- metallb: Deploys the Metal LoadBalancer, which is useful for any services (Does not work on MacOS).  The
  typical IP range shown below is typical.
  Gets rid of the "pending" external-ips on LoadBalancer services.
- registry: Deploys a local container registry on the cluster. See the [built-in registry docs](https://microk8s.io/docs/registry-built-in) for more information.
- storage: Allocates storage from the host for the cluster to use.

```bash
microk8s enable dashboard dns gpu helm3 registry storage metallb:10.64.140.43-10.64.140.49
```

The registry is not secure, so `/etc/docker/daemon.json` needs to be updated to include:

```text
{
  "insecure-registries" : ["localhost:32000"]
}
```

Your single-node Kubernetes cluster should be good to go.  On Linux, use the following commands to
get the login token for the dashboard.  The token will be the very long string in the `Data`
section after the word `token:`.

```bash
token=$(microk8s kubectl -n kube-system get secret | grep default-token | cut -d " " -f1)
microk8s kubectl -n kube-system describe secret $token
```

To view the dashboard, setup port-forwarding of the dashboard with the following command.

```bash
microk8s kubectl port-forward -n kube-system service/kubernetes-dashboard 10443:443
```

The dashboard will be at [https://127.0.0.1:10443](https://127.0.0.1:10443), with
the token for login given above.

## Deploy JupyterHub and DaskGateway

Cluster deployments are managed using Helm, which is a slick system used by both Jupyter and Dask.
First images, need to be pushed to the container repository.  Then, helm charts have to be deployed.
Each helm chart has a small bit of custom configuration we add with the yml files given to the
 `--values` flags.

### Cloud

TODO

```bash
docker push gcr.io/starmap-251322/starmap_worker
docker push gcr.io/starmap-251322/starmap_notebook
```

### Local

```bash
docker push localhost:32000/starmap_worker
docker push localhost:32000/starmap_notebook
```

Adding the helm repositories only has to be done once.

```bash
microk8s helm3 repo add jupyterhub https://jupyterhub.github.io/helm-chart/
microk8s helm3 repo add dask-gateway https://dask.org/dask-gateway-helm-repo/
microk8s helm3 repo update
```

```bash
microk8s kubectl create namespace starmap
microk8s helm3 upgrade --install jhub jupyterhub/jupyterhub --namespace starmap --version 0.9.0 --values local_jhub_config.yml
microk8s helm3 upgrade --install dask-gateway dask-gateway/dask-gateway --namespace starmap --version 0.7.1 --values local_dg_config.yml
```
