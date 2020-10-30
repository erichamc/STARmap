#!/bin/bash
#
# Script to start workers that manage sending DataJoint work to Dask clusters.

helm upgrade \
    --wait \
    --install
    workers
    worker/
    --values worker/values.yaml
