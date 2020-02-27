"""Startup the starmap cluster.

Starts GKE node pools and installs drivers.
"""
import argparse
import subprocess
import time

#from google.cloud import container
from google.cloud import container_v1beta1 as container

NVIDIA_DAEMONSET = ('https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/'
                    'nvidia-driver-installer/cos/daemonset-preloaded.yaml')


class GkeStartupError(Exception):
    """Exception raised when cluster did start up."""


def main(cpu_nodes, io_nodes, gpu_nodes, stitcher_nodes, project_id, zone, cluster_name):
    """Startup GKE container cluster nodes, including nvidia drivers."""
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
        'initial_node_count': cpu_nodes,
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

    node_pool_io = {
        'name': 'worker-io-pool',
        'initial_node_count': io_nodes,
        'config': {
            'labels': {
                'worker': 'io',
            },
            'machine_type': 'n2-highmem-8',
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
        'initial_node_count': gpu_nodes,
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
        'initial_node_count': stitcher_nodes,
        'config': {
            'labels': {
                'worker': 'stitcher',
            },
            'accelerators': [{
                'accelerator_count': 2,
                'accelerator_type': 'nvidia-tesla-p100',
            }],
            'machine_type': 'n1-highmem-32',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'preemptible': False,
            'disk_type': 'pd-ssd',
            'disk_size_gb': 1000,
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 10,
        },
    }

    cluster = {
        'name': cluster_name,
        'node_pools': [node_pool_default, node_pool_cpu, node_pool_io, node_pool_gpu, node_pool_stitcher],
    }

    print('Creating cluster')
    client = container.ClusterManagerClient()
    cluster_response = client.create_cluster(project_id, zone, cluster)

    for i in range(60):
        if i:
            time.sleep(10)
            print('...waiting')
        cluster = client.get_cluster(project_id, zone, cluster_name)
        if cluster.status == container.enums.Cluster.Status.RUNNING:
            print('...created successfully')
            break
    else:
        raise GkeStartupError('Timed out waiting for cluster %s in state: %s' % (cluster_name, cluster.status))

    print()
    print('Installing nvidia drivers')
    subprocess.run(['gcloud', 'container', 'clusters', 'get-credentials', cluster_name], check=True)
    subprocess.run(['kubectl', 'apply', '-f', NVIDIA_DAEMONSET], check=True)

    print()
    print('To install K8s workloads:')
    print('$ helm install happy-panda ./chart')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()  # pylint: disable=invalid-name
    parser.add_argument('--cpu_nodes', type=int, default=2, help='Number of CPU-only nodes')
    parser.add_argument('--io_nodes', type=int, default=2, help='Number of high-IO nodes')
    parser.add_argument('--gpu_nodes', type=int, default=2, help='Number of GPU nodes')
    parser.add_argument('--stitcher_nodes', type=int, default=2, help='Number of stitcher (GPU + big disk) nodes')
    parser.add_argument('--project_id',
                        default='starmap-251322',
                        help='Google Cloud Project ID to run the cluster under')
    parser.add_argument('--zone', default='us-central1-c', help='Google Cloud Zone to run the cluster within')
    parser.add_argument('--cluster_name', default='starmap', help='Name to give to new cluster')
    args = parser.parse_args()  # pylint: disable=invalid-name

    main(args.cpu_nodes, args.io_nodes, args.gpu_nodes, args.stitcher_nodes, args.project_id, args.zone,
         args.cluster_name)
