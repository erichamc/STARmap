#!/bin/bash

set -e
set -x

export REPO=${REPO:-gcr.io/starmap-251322}
export COMMIT=$(git rev-parse --short HEAD)
export VERSION_FRONTEND=$(<version_frontend.txt)

echo "Creating frontend container at commit=${COMMIT}"

docker-compose -f docker-compose.frontend.yml build frontend

echo "Tagging frontend container with ${VERSION_FRONTEND}"

docker tag ${REPO}/starmap_frontend:${COMMIT}  ${REPO}/starmap_frontend:${VERSION_FRONTEND}

echo "Pushing frontend"

docker push ${REPO}/starmap_frontend:${VERSION_FRONTEND}
