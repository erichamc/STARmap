#!/bin/bash
#
# Copy state and vars to the cloud for safe-keeping

for f in $(ls */*.auto.tfvars); do gsutil cp $f gs://starmap-terraform/tfvars/$f; done
