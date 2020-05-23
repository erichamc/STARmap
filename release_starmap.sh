#!/bin/bash

REPO=${REPO:-gcr.io/starmap-251322}
COMMIT=$(git rev-parse --short HEAD)
VERSION_DASK_GPU=$(<version_dask_gpu.txt)
VERSION_STARMAP=$(<version_starmap.txt)

echo "Creating starmap containers at commit=${COMMIT}, using dask_gpu containers ${VERSION_DASK_GPU}"

echo docker-compose -f docker-compose.starmap.yml build starmap_worker starmap_notebook

echo "Tagging starmap containers with ${VERSION_STARMAP}"

echo docker tag ${REPO}/starmap_worker:${COMMIT} ${REPO}/starmap_worker:${VERSION_STARMAP}
echo docker tag ${REPO}/starmap_notebook:${COMMIT} ${REPO}/starmap_notebook:${VERSION_STARMAP}
