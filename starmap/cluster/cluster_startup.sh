#/bin/bash

# Start up a cluster.  By default, it creates a node pool named default-pool, which we delete.
gcloud beta container clusters create starmap
gcloud beta container node-pools delete default-pool

# Create workers with many CPUs for doing computations.
gcloud beta container node-pools create worker-cpu-pool \
    --node-labels worker=cpu \
    --machine-type n1-highmem-2 \
    --num-nodes 1 \
    --enable-autoscaling \
    --min-nodes 1 \
    --max-nodes 5

# Create single-CPU workers with GPUs.
gcloud beta container node-pools create worker-gpu-pool \
    --node-labels worker=gpu \
    --machine-type n1-highmem-2 \
    --accelerator type=nvidia-tesla-t4,count=2 \
    --num-nodes 1 \
    --enable-autoscaling \
    --min-nodes 1 \
    --max-nodes 5

# Create workers with a GPU, many CPUS, and a large disk.
gcloud beta container node-pools create worker-cpu-gpu-disk-pool \
    --node-labels worker=cpu_gpu_disk \
    --machine-type n1-highmem-16 \
    --accelerator type=nvidia-tesla-t4,count=1 \
    --disk-size=10TB \
    --num-nodes 1 \
    --enable-autoscaling \
    --min-nodes 1 \
    --max-nodes 5

# This daemonset will cause the GPU drivers to be installed on every node with a GPU.
kubectl apply \
    -f https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/nvidia-driver-installer/cos/daemonset-preloaded.yaml

# Setup tiller account, which is what helm uses for communication.
kubectl \
    --namespace kube-system \
    create serviceaccount tiller
kubectl create clusterrolebinding tiller \
    --clusterrole cluster-admin \
    --serviceaccount=kube-system:tiller
helm init --service-account tiller --wait

# Security harden the helm/tiller deployment.
kubectl patch deployment tiller-deploy \
    --namespace=kube-system \
    --type=json \
    --patch='[{"op": "add", "path": "/spec/template/spec/containers/0/command", "value": ["/tiller", "--listen=localhost:44134"]}]'

# Start up dask clustere pods: jupyter notebook, scheduler, and several worker podse
helm install ./chart

#kubectl autoscale pod worker-cpu --min=1 --max=5 --cpu-percent=50
#kubectl autoscale pod worker-gpu --min=1 --max=5 --cpu-percent=50
#kubectl autoscale pod worker-cpu-gpu-disk --min=1 --max=5 --cpu-percent=50
