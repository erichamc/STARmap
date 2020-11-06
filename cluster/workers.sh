#!/bin/bash
#
# Script to start workers that manage sending DataJoint work to Dask clusters.

helm upgrade \
    --wait \
    --install
    --namespace dhub \
    workers
    worker/
    --values worker/values.yaml
