"""Startup the starmap cluster.

Starts Kubernetes node pools and installs drivers.
Starts Kubernetes pods for jupyter, dask workers, and dask scheduler.

Example of how to manually scale a pod:
$ kubectl scale deployment.v1.apps/happy-panda-starmap-dask-worker-cpu --replicas=30
"""
import os
import subprocess
import time

#from google.cloud import container
from google.cloud import container_v1beta1 as container

NVIDIA_DAEMONSET = ('https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/'
                    'nvidia-driver-installer/cos/daemonset-preloaded.yaml')


class ClusterStartupError(Exception):
    """Exception raised when cluster did start up."""


def main():
    """Startup Kubernetes cluster nodes and pods."""
    project_id = 'starmap-251322'
    zone = 'us-central1-c'
    cluster_name = 'starmap'
    helm_name = 'happy-panda'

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
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 3,
        }
    }

    node_pool_cpu = {
        'name': 'worker-cpu-pool',
        'initial_node_count': 1,
        'config': {
            'labels': {
                'worker': 'cpu',
            },
            'machine_type': 'n1-highmem-8',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'preemptible': True,
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 20,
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
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 20,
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
            'preemptible': True,
            'disk_type': 'pd-ssd',
            'disk_size_gb': 2000,
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 6,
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
        raise ClusterStartupError('Timed out waiting for cluster %s in state: %s' % (cluster_name, cluster.status))

    subprocess.run(['gcloud', 'container', 'clusters', 'get-credentials', cluster_name], check=True)

    subprocess.run(['kubectl', 'apply', '-f', NVIDIA_DAEMONSET], check=True)

    chart_dir = os.path.join(os.path.dirname(__file__), 'chart')
    subprocess.run(['helm', 'install', helm_name, chart_dir], check=True)

    print()
    print('=' * 80)
    print()
    print('Additional setup commands: ')
    print()
    print('To update the pods after pushing new docker images:')
    print('helm upgrade %s ./chart' % helm_name)
    print()
    print('To update the pods with a change in replicas:')
    print('helm upgrade %s ./chart --set worker_cpu.replicas=50,worker_gpu.replicas=20,worker_stitcher.replicas=6' %
          helm_name)
    print()
    print('Optional auto-scaling command template:')
    print('kubectl autoscale deployment happy-panda-starmap-dask-worker-cpu --cpu-percent=50 --min=1 --max=10')


if __name__ == '__main__':
    main()
