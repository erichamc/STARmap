 #!/bin/bash

set -e

echo
echo 'Installing Downsample Cluster'
echo
kubectl create -f deploy.yml
