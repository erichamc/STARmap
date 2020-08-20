 #!/bin/bash

set -e

echo
echo 'Accessing Cloud Secrets'
TOKEN="$(gcloud secrets versions access 1 --secret=jhub-token)"
CLIENT="$(gcloud secrets versions access 1 --secret=google-client-id)"
SECRET="$(gcloud secrets versions access 1 --secret=google-client-secret)"


echo
echo 'Installing Dask Cluster (error about "overwrite table with non table" is OK)'
echo
helm upgrade \
    --namespace dask-gateway \
    --install dask-gateway dask-gateway/dask-gateway \
    --version 0.8.0 \
    --values dask_gateway.yml

echo
echo 'Installing JupyterHub'
echo
helm upgrade \
    --namespace jupyterhub \
    --install jupyterhub jupyterhub/jupyterhub \
    --version 0.9.0 \
    --values jupyterhub.yml \
    --set proxy.secretToken=${TOKEN} \
    --set auth.google.clientId=${CLIENT} \
    --set auth.google.clientSecret=${SECRET}
