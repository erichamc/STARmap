#/bin/bash

# Start up a cluster with some highmem workers.
gcloud beta container clusters create starmap2 \
    --node-labels worker=default \
    --machine-type n1-highmem-8 \
    --scopes storage-full \
    --num-nodes 2 \
    --enable-autoscaling \
    --min-nodes 0 \
    --max-nodes 20

# Create CPU workers.
gcloud beta container node-pools create worker-cpu-pool \
    --preemptible \
    --node-labels worker=cpu \
    --machine-type n1-highmem-8 \
    --scopes=storage-full \
    --num-nodes 1 \
    --enable-autoscaling \
    --min-nodes 0 \
    --max-nodes 20

# Create GPU workers.
gcloud beta container node-pools create worker-gpu-pool \
    --preemptible \
    --node-labels worker=gpu \
    --accelerator type=nvidia-tesla-p100,count=2 \
    --machine-type n1-highmem-8 \
    --scopes=storage-full \
    --num-nodes 1 \
    --enable-autoscaling \
    --min-nodes 0 \
    --max-nodes 20

# Create Stitching Workers (GPU, large disk) - non-preemptible for now.
gcloud beta container node-pools create worker-stitcher-pool \
    --node-labels worker=stitcher \
    --accelerator type=nvidia-tesla-p100,count=2 \
    --machine-type n1-standard-32 \
    --scopes=storage-full \
    --disk-type=pd-ssd \
    --disk-size=1000GB \
    --num-nodes 1 \
    --enable-autoscaling \
    --min-nodes 0 \
    --max-nodes 6

# This daemonset will cause the GPU drivers to be installed on every node with a GPU.
kubectl apply \
    -f https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/nvidia-driver-installer/cos/daemonset-preloaded.yaml

# Start up dask clustere pods: jupyter notebook, scheduler, and several worker pods.
# Use the recently released helm v3, as it requires much less setup than helm v2.
helm install happy-panda ./chart

# How to scale a Kubernetes deployment created by Helm
kubectl scale deployment.v1.apps/happy-panda-starmap-dask-worker-cpu --replicas=300
kubectl scale deployment.v1.apps/happy-panda-starmap-dask-worker-gpu --replicas=30
