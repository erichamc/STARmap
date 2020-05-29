"""Startup the starmap cluster.

Starts GKE node pools and installs drivers.
"""
import argparse
import subprocess
import time

from google.cloud import container

NVIDIA_DAEMONSET = ('https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/'
                    'nvidia-driver-installer/cos/daemonset-preloaded.yaml')


def create_user_pool(name, machine_type, count=0, accelerators=0):
    spec = {
        'name': name,
        'initial_node_count': count,
        'config': {
            'machine_type': machine_type,
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'disk_size_gb': 200,
            'labels': {
                'hub.jupyter.org/node-purpose': 'user',
            },
            'taints': [{
                'key': 'hub.jupyter.org/dedicated',
                'value': 'user',
                'effect': 'NO_SCHEDULE'
            }],
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 5,
        },
    }
    if accelerators:
        spec['config']['accelerators'] = [{
            'accelerator_count': accelerators,
            'accelerator_type': 'nvidia-tesla-p100',
        }]
    return spec


def create_worker_pool(name, count, accelerators=False):
    spec = {
        'name': name,
        'initial_node_count': count,
        'config': {
            'machine_type': 'n1-highmem-32',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'disk_size_gb': 200,
            'preemptible': True,
            # 'taints': [{
            #     'key': 'k8s.dask.org/dedicated',
            #     'value': 'worker',
            #     'effect': 'NO_SCHEDULE'
            # }],
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 10,
        },
    }
    if accelerators:
        spec['config']['accelerators'] = [{
            'accelerator_count': 2,
            'accelerator_type': 'nvidia-tesla-p100',
        }]
    return spec


class GkeStartupError(Exception):
    """Exception raised when cluster did start up."""


def main(service_account_cred_file, nodes_small, nodes_large, nodes_large_gpu, nodes_worker, project_id, zone,
         cluster_name):
    """Startup GKE container cluster nodes, including nvidia drivers."""
    manager_pool = {
        'name': 'manager-pool',
        'initial_node_count': 1,
        'config': {
            'machine_type': 'n1-standard-2',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'disk_size_gb': 50,
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 5,
        },
    }

    user_pool_small = create_user_pool('jhub-user-pool-small', 'n1-highmem-4', nodes_small)
    user_pool_large = create_user_pool('jhub-user-pool-large', 'n1-highmem-32', nodes_large)
    user_pool_large_gpu = create_user_pool('jhub-user-pool-large-gpu', 'n1-highmem-32', nodes_large_gpu, accelerators=2)
    worker = create_worker_pool('dask-worker-pool', nodes_worker)
    worker_gpu = create_worker_pool('dask-worker-pool-gpu', nodes_worker, accelerators=True)

    cluster = {
        'name': cluster_name,
        'node_pools': [manager_pool, user_pool_small, user_pool_large, user_pool_large_gpu, worker, worker_gpu],
        # The following creates a "VPC-native" cluster, which can talk directly to cloud sql.
        'ip_allocation_policy': {
            'use_ip_aliases': True,
            'create_subnetwork': True,
        },
    }

    print('Creating cluster')
    client = container.ClusterManagerClient.from_service_account_file(service_account_cred_file)
    # parent=f'/projects/{project_id}/locations/{zone}'
    client.create_cluster(cluster, project_id=project_id, zone=zone)

    for i in range(60):
        if i:
            time.sleep(10)
            print('...waiting')
        # name=f'/projects/{project_id}/locations/{zone}/clusters/{cluster_name}'
        cluster = client.get_cluster(project_id=project_id, zone=zone, cluster_id=cluster_name)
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
    print('Cluster created')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()  # pylint: disable=invalid-name

    parser.add_argument('--service_account_cred_file',
                        type=str,
                        help='Path to json file containing service account credentials.')

    parser.add_argument('--user_small_nodes', type=int, default=0, help='Number of small user nodes')
    parser.add_argument('--user_large_nodes', type=int, default=0, help='Number of large user nodes')
    parser.add_argument('--user_large_gpu_nodes', type=int, default=0, help='Number of large+gpu user nodes')
    parser.add_argument('--worker_nodes', type=int, default=0, help='Number of worker nodes')

    parser.add_argument('--project_id',
                        default='starmap-251322',
                        help='Google Cloud Project ID to run the cluster under')
    parser.add_argument('--zone', default='us-central1-c', help='Google Cloud Zone to run the cluster within')
    parser.add_argument('--cluster_name', default='starmap', help='Name to give to new cluster')

    args = parser.parse_args()  # pylint: disable=invalid-name

    main(args.service_account_cred_file, args.user_small_nodes, args.user_large_nodes, args.user_large_gpu_nodes,
         args.worker_nodes, args.project_id, args.zone, args.cluster_name)
