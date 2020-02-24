"""Startup the starmap cluster.

Starts GKE node pools and installs drivers.


Run Helm to startup Kubernetes pods for jupyter, dask workers, and dask scheduler:
$ helm install happy-panda ./chart

To update pods after pushing new docker images
$ helm upgrade happy-panda ./chart

To change replicas over the different pods:
$ helm upgrade happy-panda ./chart --set worker_cpu.replicas=50,worker_gpu.replicas=20,worker_stitcher.replicas=6


kubectl autoscale deployment happy-panda-starmap-dask-worker-cpu --cpu-percent=50 --min=1 --max=10

Example of how to manually scale a pod, or turn on autoscaling:
$ kubectl scale deployment.v1.apps/happy-panda-starmap-dask-worker-cpu --replicas=30
$ kubectl autoscale deployment happy-panda-starmap-dask-worker-cpu --cpu-percent=50 --min=1 --max=10
"""
import subprocess
import time

#from google.cloud import container
from google.cloud import container_v1beta1 as container

NVIDIA_DAEMONSET = ('https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/'
                    'nvidia-driver-installer/cos/daemonset-preloaded.yaml')


class GkeStartupError(Exception):
    """Exception raised when cluster did start up."""


def main():
    """Startup GKE container cluster nodes, including nvidia drivers."""
    project_id = 'starmap-251322'
    zone = 'us-central1-c'
    cluster_name = 'starmap'

    node_pool_default = {
        'name': 'default-pool',
        'initial_node_count': 2,
        'config': {
            'labels': {
                'worker': 'default',
            },
            'machine_type': 'n1-highmem-8',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'preemptible': False,
            'disk_size_gb': 50,
        },
    }

    node_pool_cpu = {
        'name': 'worker-cpu-pool',
        'initial_node_count': 3,
        'config': {
            'labels': {
                'worker': 'cpu',
            },
            'machine_type': 'n2-highmem-32',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'preemptible': True,
            'disk_size_gb': 50,
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 50,
        },
    }

    node_pool_gpu = {
        'name': 'worker-gpu-pool',
        'initial_node_count': 1,
        'config': {
            'labels': {
                'worker': 'gpu',
            },
            'accelerators': [{
                'accelerator_count': 2,
                'accelerator_type': 'nvidia-tesla-p100',
            }],
            'machine_type': 'n1-highmem-8',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'preemptible': True,
            'disk_size_gb': 50,
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 50,
        },
    }

    node_pool_stitcher = {
        'name': 'worker-stitcher-pool',
        'initial_node_count': 1,
        'config': {
            'labels': {
                'worker': 'stitcher',
            },
            'accelerators': [{
                'accelerator_count': 1,
                'accelerator_type': 'nvidia-tesla-p100',
            }],
            'machine_type': 'n1-standard-16',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'preemptible': False,
            'disk_type': 'pd-ssd',
            'disk_size_gb': 4000,
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 10,
        },
    }

    cluster = {
        'name': cluster_name,
        'node_pools': [node_pool_default, node_pool_cpu, node_pool_gpu, node_pool_stitcher],
    }

    client = container.ClusterManagerClient()
    cluster_response = client.create_cluster(project_id, zone, cluster)

    for i in range(60):
        if i:
            time.sleep(10)
        cluster = client.get_cluster(project_id, zone, cluster_name)
        if cluster.status == container.enums.Cluster.Status.RUNNING:
            print('Cluster created successfully')
            break
    else:
        raise GkeStartupError('Timed out waiting for cluster %s in state: %s' % (cluster_name, cluster.status))

    subprocess.run(['gcloud', 'container', 'clusters', 'get-credentials', cluster_name], check=True)
    subprocess.run(['kubectl', 'apply', '-f', NVIDIA_DAEMONSET], check=True)

    print()
    print('To install K8s workloads:')
    print('$ helm install happy-panda ./chart')


if __name__ == '__main__':
    main()
