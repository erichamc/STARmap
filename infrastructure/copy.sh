#!/bin/bash
#
# Copy sensitive vars to the cloud.

for f in $(ls */sensitive.auto.tfvars); do gsutil cp $f gs://starmap-terraform/tfvars/$f; done
