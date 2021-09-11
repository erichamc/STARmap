#!/bin/bash
#
# Copy state and vars to the cloud for safe-keeping

for f in $(ls */terraform.tfvars); do gsutil cp $f gs://starmap-terraform/tfvars/$f; done
