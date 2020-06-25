"""Manage the starmap clusters and node pools."""
import argparse
import subprocess
import tempfile
import time

from google.cloud import container

MANAGER = 'manager'
MANAGER_LARGE = 'manager_large'
USER_SMALL = 'user_small'
USER_LARGE = 'user_large'
USER_LARGE_GPU = 'user_large_gpu'
DASK_WORKER = 'worker'
DASK_WORKER_IO = 'worker_io'
DASK_WORKER_GPU = 'worker_gpu'
DASK_WORKER_STITCH = 'worker_stitch'
DOWNSAMPLE = 'downsample'
POOLS = [
    MANAGER, MANAGER_LARGE, USER_SMALL, USER_LARGE, USER_LARGE_GPU, DASK_WORKER, DASK_WORKER_IO, DASK_WORKER_GPU,
    DASK_WORKER_STITCH, DOWNSAMPLE
]
NVIDIA_DAEMONSET = ('https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/'
                    'nvidia-driver-installer/cos/daemonset-preloaded.yaml')


class GkeStartupError(Exception):
    """Exception raised when cluster does not start up."""


def main(service_account_cred_file, project_id, zone, cluster_name, create_cluster, pools):
    """Manage the starmap clusters and node pools."""

    pool_configs = []
    if MANAGER in pools:
        pool_configs.append(create_manager_pool('manager-pool', 'n1-standard-2'))
    if MANAGER_LARGE in pools:
        pool_configs.append(create_manager_pool('manager-pool-large', 'n1-highmem-4'))
    if USER_SMALL in pools:
        pool_configs.append(create_user_pool('jhub-user-pool-small', 'n1-highmem-4'))
    if USER_LARGE in pools:
        pool_configs.append(create_user_pool('jhub-user-pool-large', 'n1-highmem-32'))
    if USER_LARGE in pools:
        pool_configs.append(create_user_pool('jhub-user-pool-large-gpu', 'n1-highmem-32', accelerators=2))
    if DASK_WORKER in pools:
        pool_configs.append(create_worker_pool('dask-worker-pool', 'n1-highmem-32', max_count=100))
    if DASK_WORKER_GPU in pools:
        pool_configs.append(create_worker_pool('dask-worker-pool-gpu', 'n1-highmem-8', accelerators=1, max_count=200))
    if DASK_WORKER_IO in pools:
        pool_configs.append(create_worker_pool('dask-worker-pool-io-a', 'n1-highmem-4', purpose='io', max_count=200))
    if DASK_WORKER_STITCH in pools:
        pool_configs.append(create_stitcher_pool('dask-worker-pool-stitch-a'))
    if DOWNSAMPLE in pools:
        pool_configs.append(create_downsample_pool('downsample'))

    client = container.ClusterManagerClient.from_service_account_file(service_account_cred_file)

    if create_cluster:
        print('Creating cluster')
        cluster_config = {
            'name': cluster_name,
            'node_pools': pool_configs,
            'ip_allocation_policy': {
                'use_ip_aliases': True,
                'create_subnetwork': True,
            },
        }

        # parent=f'/projects/{project_id}/locations/{zone}'
        client.create_cluster(cluster_config, project_id=project_id, zone=zone)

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

        print('Fetching credentials')
        subprocess.run(['gcloud', 'container', 'clusters', 'get-credentials', '--zone', zone, cluster_name], check=True)

        print('Installing nvidia driver loader')
        subprocess.run(['kubectl', 'apply', '-f', NVIDIA_DAEMONSET], check=True)

        print('Installing node termination handler (to avoid problems with pre-emptibles and GPUs)')
        tmpdir = tempfile.mkdtemp()
        repo = 'https://github.com/GoogleCloudPlatform/k8s-node-termination-handler.git'
        subprocess.run(['git', 'clone', repo, tmpdir], check=True)
        subprocess.run(['kubectl', 'apply', '-k', f'{tmpdir}/deploy/'], check=True)

        print()
        print('Cluster created')
    else:
        for pool_config in pool_configs:
            node_pool_name = pool_config['name']
            print('Creating node pool: %s' % node_pool_name)
            client.create_node_pool(pool_config, project_id=project_id, zone=zone, cluster_id=cluster_name)

            for i in range(60):
                if i:
                    time.sleep(10)
                    print('...waiting')
                # name=f'/projects/{project_id}/locations/{zone}/clusters/{cluster_name}'
                node_pool = client.get_node_pool(project_id=project_id,
                                                 zone=zone,
                                                 cluster_id=cluster_name,
                                                 node_pool_id=node_pool_name)
                if node_pool.status == container.enums.NodePool.Status.RUNNING:
                    print('...created successfully')
                    break
            else:
                raise GkeStartupError('Timed out waiting for node pool %s in state: %s' %
                                      (node_pool_name, node_pool.status))
        print('Node pools created: %s' % pools)


def create_manager_pool(name, machine_type):
    return {
        'name': name,
        'initial_node_count': 1,
        'config': {
            'machine_type': machine_type,
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'disk_size_gb': 50,
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 5,
        },
    }


def create_user_pool(name, machine_type, accelerators=0):
    spec = {
        'name': name,
        'initial_node_count': 0,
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


def create_worker_pool(name, machine_type, purpose=None, accelerators=0, max_count=10):
    spec = {
        'name': name,
        'initial_node_count': 0,
        'config': {
            'machine_type': machine_type,
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'disk_size_gb': 100,
            'preemptible': True,
            'taints': [{
                'key': 'k8s.dask.org/dedicated',
                'value': 'worker',
                'effect': 'NO_SCHEDULE'
            }],
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': max_count,
        },
    }

    if purpose:
        spec['config']['labels'] = {
            'starmap.org/node-purpose': purpose,
        }

    if accelerators:
        spec['config']['accelerators'] = [{
            'accelerator_count': accelerators,
            'accelerator_type': 'nvidia-tesla-p100',
        }]
    return spec


def create_stitcher_pool(name):
    taints = [{
        'key': 'k8s.dask.org/dedicated',
        'value': 'worker',
        'effect': 'NO_SCHEDULE'
    }, {
        'key': 'starmap.org/role',
        'value': 'stitcher',
        'effect': 'NO_SCHEDULE'
    }]
    return {
        'name': name,
        'initial_node_count': 0,
        'config': {
            'machine_type': 'n1-highmem-16',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'disk_size_gb': 1500,
            'disk_type': 'pd-ssd',
            # 'accelerators': [{
            #     'accelerator_count': 1,
            #     'accelerator_type': 'nvidia-tesla-p100'
            # }],
            'preemptible': True,
            'taints': taints,
            'labels': {
                'starmap.org/node-purpose': 'stitch',
            },
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 50,
        },
    }


def create_downsample_pool(name):
    scopes = [
        'https://www.googleapis.com/auth/compute', 'https://www.googleapis.com/auth/devstorage.full_control',
        'https://www.googleapis.com/auth/taskqueue', 'https://www.googleapis.com/auth/logging.write',
        'https://www.googleapis.com/auth/cloud-platform', 'https://www.googleapis.com/auth/servicecontrol',
        'https://www.googleapis.com/auth/service.management.readonly', 'https://www.googleapis.com/auth/trace.append'
    ]
    taints = [{'key': 'starmap.org/role', 'value': 'igneous', 'effect': 'NO_SCHEDULE'}]
    return {
        'name': name,
        'initial_node_count': 1,
        'config': {
            'machine_type': 'n1-highcpu-16',
            'disk_size_gb': 10,
            'oauth_scopes': scopes,
            'preemptible': True,
            'taints': taints,
            'labels': {
                'starmap.org/node-purpose': 'igneous',
            },
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 1,
            'max_node_count': 800,
        },
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser()  # pylint: disable=invalid-name

    parser.add_argument('--service_account_cred_file',
                        type=str,
                        help='Path to json file containing service account credentials.')

    parser.add_argument('--project_id',
                        default='starmap-251322',
                        help='Google Cloud Project ID to run the cluster under')
    parser.add_argument('--zone', default='us-central1-c', help='Google Cloud Zone to run the cluster within')
    parser.add_argument('--cluster_name', default='starmap', help='Name of K8s cluster')

    parser.add_argument('--create_cluster', action='store_true', help='If true, also start cluster from scratch')
    parser.add_argument('--pools', nargs='+', choices=POOLS, required=True, help='List of node pools to start up')

    args = parser.parse_args()  # pylint: disable=invalid-name
    main(args.service_account_cred_file, args.project_id, args.zone, args.cluster_name, args.create_cluster, args.pools)
