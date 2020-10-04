 #!/bin/bash

set -e

echo
echo 'Installing nvidia driver loader'
echo
kubectl apply -f https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/nvidia-driver-installer/cos/daemonset-preloaded.yaml

echo
echo 'Installing node termination handler (to avoid problems with pre-emptibles and GPUs)'
echo
TEMPDIR="$(mktemp -d)"
git clone https://github.com/GoogleCloudPlatform/k8s-node-termination-handler.git ${TEMPDIR}
kubectl apply -k ${TEMPDIR}/deploy

echo
echo 'Creating namespaces'
echo
for namespace in jupyterhub dask-gateway frontend; do
    kubectl create namespace ${namespace}
done
