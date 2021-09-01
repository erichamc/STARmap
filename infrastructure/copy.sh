#!/bin/bash
#
# Copy state and vars to the cloud for safe-keeping

for f in $(ls */terraform.tf{state,vars}); do gsutil cp $f gs://starmap-prod/infrastructure/$f; done
