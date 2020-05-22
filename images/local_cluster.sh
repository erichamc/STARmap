#!/bin/bash
#
# WIP: For added flexibility to do pieces of this, probably best to move this into python or a
# cloud config tools.

set -e

if [ -z "$DB_PASS" ]; then
      echo "\$DB_PASS is empty"
      exit 1
fi

echo "Installing cluster"
sudo snap install microk8s --classic --channel=1.18/stable
sudo chown -f -R $USER ~/.kube
microk8s status --wait-ready

echo
echo "Enabling microk8s add-ons"
microk8s enable \
      dashboard \
      dns \
      gpu \
      helm3 \
      registry \
      storage \
      metallb:10.64.140.43-10.64.140.49

sleep 60

echo
echo "Pushing worker (image 1 of 2)"
docker push localhost:32000/starmap_worker

echo
echo "Pushing notebook (image 2 of 2)"
docker push localhost:32000/starmap_notebook

echo
echo "Installing JupyterHub/Lab"
microk8s kubectl create namespace jupyterhub
microk8s helm3 upgrade \
      --namespace jupyterhub \
      --install jupyterhub jupyterhub/jupyterhub  \
      --version 0.9.0 \
      --values local_jhub_config.yml \
      --set-string proxy.secretToken=$(openssl rand -hex 32) \
      --set-string "singleuser.extraEnv.STARMAP_DB_PASS=${DB_PASS}"

echo
echo "Not installing Dask Gateway"
#microk8s kubectl create namespace dask-gateway
#microk8s helm3 upgrade --namespace dask-gateway --install dask-gateway dask-gateway/dask-gateway --version 0.7.1 --values local_dg_config.yml

token=$(microk8s kubectl -n kube-system get secret | grep default-token | cut -d " " -f1)
microk8s kubectl -n kube-system describe secret $token

echo
echo Use the token above to login to the dashboard on https://127.0.0.1:10443
echo
microk8s kubectl port-forward -n kube-system service/kubernetes-dashboard 10443:443
