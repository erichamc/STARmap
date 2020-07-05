#!/bin/bash

set -e
set -x

export REPO=${REPO:-gcr.io/starmap-251322}
export COMMIT=$(git rev-parse --short HEAD)
export VERSION=$(<version.txt)

echo "Creating container at commit=${COMMIT}"

# Force skip the reading of .env file
# https://github.com/docker/compose/issues/6741#issuecomment-596205657
docker-compose --env-file /dev/null build

echo "Tagging container with ${VERSION}"

docker tag ${REPO}/starmap_frontend:${COMMIT}  ${REPO}/starmap_frontend:${VERSION}

echo "Pushing"

docker push ${REPO}/starmap_frontend:${VERSION}
