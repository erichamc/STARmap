#!/bin/bash

REPO=${REPO:-gcr.io/starmap-251322}
COMMIT=$(git rev-parse --short HEAD)
VERSION_DASK_GPU=$(<version_dask_gpu.txt)

echo "Creating dask_gpu containers at commit=${COMMIT}"

echo docker-compose -f docker-compose.dask_gpu.yml build dask_gpu_worker dask_gpu_notebook

echo "Tagging dask_gpu containers with ${VERSION_DASK_GPU}"

echo docker tag ${REPO}/dask_gpu_worker:${COMMIT} ${REPO}/dask_gpu_worker:${VERSION_DASK_GPU}
echo docker tag ${REPO}/dask_gpu_notebook:${COMMIT} ${REPO}/dask_gpu_notebook:${VERSION_DASK_GPU}
