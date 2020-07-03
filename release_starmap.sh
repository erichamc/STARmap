#!/bin/bash

set -e
set -x

export REPO=${REPO:-gcr.io/starmap-251322}
export COMMIT=$(git rev-parse --short HEAD)
export VERSION_DASK_GPU=$(<version_dask_gpu.txt)
export VERSION_STARMAP=$(<version_starmap.txt)

echo "Creating starmap containers at commit=${COMMIT}, using dask_gpu containers ${VERSION_DASK_GPU}"

docker-compose -f docker-compose.starmap.yml build --parallel starmap_worker starmap_notebook

echo "Tagging starmap containers with ${VERSION_STARMAP}"

docker tag ${REPO}/starmap_worker:${COMMIT} ${REPO}/starmap_worker:${VERSION_STARMAP}
docker tag ${REPO}/starmap_notebook:${COMMIT} ${REPO}/starmap_notebook:${VERSION_STARMAP}

echo "Pushing worker"

docker push ${REPO}/starmap_worker:${VERSION_STARMAP}

echo "Pushing notebook"

docker push ${REPO}/starmap_notebook:${VERSION_STARMAP}
