#!/bin/bash

REPO=${REPO:-gcr.io/starmap-251322}
COMMIT=$(git rev-parse --short HEAD)
VERSION_VIEWER=$(<version_viewer.txt)

echo "Creating viewer container at commit=${COMMIT}"

echo docker-compose -f docker-compose.viewer.yml build viewer

echo "Tagging viewer container with ${VERSION_VIEWER}"

echo docker tag ${REPO}/viewer:${COMMIT}  ${REPO}/viewer:${VERSION_VIEWER}
