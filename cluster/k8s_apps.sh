#!/bin/bash
#
# If https is not working, check logs in traefik container of autohttps pod.    **'
# If the ACME challenge is not working, delete the autohttps pod and wait for   **'
# to restart.                                                                   **'

echo
echo 'Installing/Updating StarMap cluster'
echo
helm dependency update starchart
helm upgrade \
    --wait \
    --install \
    --namespace starmap \
    starchart starchart  \
    --values=starchart/values.yaml \
    --values=starchart_prod.yaml \
    --values=secrets.yaml
