#/bin/bash

# Start up a cluster with some highmem workers.
gcloud beta container clusters create starmap \
    --node-labels worker=gpu \
    --machine-type n1-highmem-8 \
    --accelerator type=nvidia-tesla-p100,count=2 \
    --scopes storage-full \
    --num-nodes 3 \
    --enable-autoscaling \
    --min-nodes 0 \
    --max-nodes 20

# # Create CPU workers.
gcloud beta container node-pools create worker-cpu-pool \
    --node-labels worker=cpu \
    --machine-type n1-highmem-8 \
    --scopes=storage-full \
    --num-nodes 3 \
    --enable-autoscaling \
    --min-nodes 0 \
    --max-nodes 20

# This daemonset will cause the GPU drivers to be installed on every node with a GPU.
kubectl apply \
    -f https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/nvidia-driver-installer/cos/daemonset-preloaded.yaml

# Start up dask clustere pods: jupyter notebook, scheduler, and several worker pods.
# Use the recently released helm v3, as it requires much less setup than helm v2.
helm install happy-panda ./chart
