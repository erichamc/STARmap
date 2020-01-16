#/bin/bash

# Start up a cluster.  By default, it creates a node pool named default-pool, which we delete.
gcloud beta container clusters create starmap
gcloud beta container node-pools delete default-pool

# Create workers with many CPUs for doing computations.
gcloud beta container node-pools create worker-cpu-pool \
    --node-labels worker=cpu \
    --machine-type n1-highmem-16 \
    --scopes=storage-full \
    --num-nodes 1 \
    --enable-autoscaling \
    --min-nodes 0 \
    --max-nodes 20

# Create single-CPU workers with GPUs.
gcloud beta container node-pools create worker-gpu-pool \
    --node-labels worker=gpu \
    --machine-type n1-highmem-2 \
    --scopes=storage-full \
    --accelerator type=nvidia-tesla-v100,count=2 \
    --num-nodes 1 \
    --enable-autoscaling \
    --min-nodes 0 \
    --max-nodes 20

# This daemonset will cause the GPU drivers to be installed on every node with a GPU.
kubectl apply \
    -f https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/nvidia-driver-installer/cos/daemonset-preloaded.yaml

# Start up dask clustere pods: jupyter notebook, scheduler, and several worker pods.
# Use the recently released helm v3, as it requires much less setup than helm v2.
helm install happy-panda ./chart
