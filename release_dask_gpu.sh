#!/bin/bash

set -e
set -x

export REPO=${REPO:-gcr.io/starmap-251322}
export COMMIT=$(git rev-parse --short HEAD)
export VERSION_DASK_GPU=$(<version_dask_gpu.txt)

echo "Creating dask_gpu containers at commit=${COMMIT}"

docker-compose -f docker-compose.dask_gpu.yml build --parallel dask_gpu_worker dask_gpu_notebook

echo "Tagging dask_gpu containers with ${VERSION_DASK_GPU}"

docker tag ${REPO}/dask_gpu_worker:${COMMIT} ${REPO}/dask_gpu_worker:${VERSION_DASK_GPU}
docker tag ${REPO}/dask_gpu_notebook:${COMMIT} ${REPO}/dask_gpu_notebook:${VERSION_DASK_GPU}
