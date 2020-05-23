#!/bin/bash

set -e
set -x

export REPO=${REPO:-gcr.io/starmap-251322}
export COMMIT=$(git rev-parse --short HEAD)
export VERSION_VIEWER=$(<version_viewer.txt)

echo "Creating viewer container at commit=${COMMIT}"

docker-compose -f docker-compose.viewer.yml build viewer

echo "Tagging viewer container with ${VERSION_VIEWER}"

docker tag ${REPO}/viewer:${COMMIT}  ${REPO}/viewer:${VERSION_VIEWER}
