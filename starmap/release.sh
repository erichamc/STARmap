#!/bin/bash

set -e
set -x

export REPO=${REPO:-gcr.io/starmap-251322}
export COMMIT=$(git rev-parse --short HEAD)
export VERSION_DASK_GPU=$(<../dask_gpu_images/version.txt)
export VERSION_STARMAP=$(<version.txt)

echo "Creating containers at commit=${COMMIT}, using dask_gpu containers ${VERSION_DASK_GPU}"

# Force skip the reading of .env file
# https://github.com/docker/compose/issues/6741#issuecomment-596205657
docker-compose --env-file /dev/null build --parallel

echo "Tagging containers with ${VERSION_STARMAP}"

docker tag ${REPO}/starmap_worker:${COMMIT} ${REPO}/starmap_worker:${VERSION_STARMAP}
docker tag ${REPO}/starmap_notebook:${COMMIT} ${REPO}/starmap_notebook:${VERSION_STARMAP}

echo "Pushing worker"

docker push ${REPO}/starmap_worker:${VERSION_STARMAP}

echo "Pushing notebook"

docker push ${REPO}/starmap_notebook:${VERSION_STARMAP}
