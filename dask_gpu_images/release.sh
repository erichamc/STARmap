#!/bin/bash

set -e
set -x

export REPO=${REPO:-gcr.io/starmap-251322}
export COMMIT=$(git rev-parse --short HEAD)
export VERSION=$(<version.txt)

echo "Creating containers at commit=${COMMIT}"

# Force skip the reading of .env file
# https://github.com/docker/compose/issues/6741#issuecomment-596205657
docker-compose --env-file /dev/null build --parallel

echo "Tagging containers with ${VERSION}"

docker tag ${REPO}/dask_gpu_worker:${COMMIT} ${REPO}/dask_gpu_worker:${VERSION}
docker tag ${REPO}/dask_gpu_notebook:${COMMIT} ${REPO}/dask_gpu_notebook:${VERSION}
