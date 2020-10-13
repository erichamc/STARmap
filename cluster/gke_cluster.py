"""Manage the starmap clusters and node pools.

The dictionaries created in this module correspond to the proto objects in the container API:
https://github.com/googleapis/python-container/blob/master/google/cloud/container_v1/proto/cluster_service.proto
"""
import argparse
import enum
import subprocess
import tempfile
import time

from google.cloud import container

NO_SCHEDULE = container.NodeTaint.Effect.NO_SCHEDULE


class GkeStartupError(Exception):
    """Exception raised when cluster does not start up."""


def main(service_account_cred_file, project_id, zone, schema):
    """Manage the starmap clusters and node pools."""

    schema_normalized = schema.replace('_', '-')
    cluster_name = f'starmap-{schema_normalized}'

    pool_configs = [
        create_manager_pool('manager-pool'),
        create_user_pool('jhub-user-pool-small', 'n1-highmem-4'),
        create_user_pool('jhub-user-pool-large', 'n1-highmem-32'),
        create_user_pool('jhub-user-pool-large-gpu', 'n1-highmem-32', accelerators=2),
        create_worker_pool('dask-worker-pool', 'n1-highmem-32', max_count=500),
        create_worker_pool('dask-worker-pool-gpu', 'n1-highmem-16', accelerators=1, max_count=1000),
        create_worker_pool('dask-worker-pool-small-gpu', 'n1-highmem-4', accelerators=1, max_count=500),
        create_worker_pool('dask-worker-pool-io', 'n1-highmem-4', purpose='io', max_count=1000),
        create_stitcher_pool('dask-worker-pool-stitch'),
    ]

    client = container.ClusterManagerClient.from_service_account_file(service_account_cred_file)

    print('Creating cluster')
    cluster = {
        'name': cluster_name,
        'initial_cluster_version': '1.16',
        'node_pools': pool_configs,
        'ip_allocation_policy': {
            'use_ip_aliases': True,
            'create_subnetwork': True,
        },
    }
    client.create_cluster(project_id=project_id, zone=zone, cluster=cluster)

    for i in range(60):
        if i:
            time.sleep(10)
            print('...waiting')
        cluster = client.get_cluster(project_id=project_id, zone=zone, cluster_id=cluster_name)
        if cluster.status == container.Cluster.Status.RUNNING:
            print('...created successfully')
            break
    else:
        raise GkeStartupError('Timed out waiting for cluster %s in state: %s' % (cluster_name, cluster.status))

    print()
    print('Fetching credentials')
    subprocess.run(['gcloud', 'container', 'clusters', 'get-credentials', '--zone', zone, cluster_name], check=True)

    print()
    print('Updating release channel')
    cmd = [
        'gcloud', 'beta', 'container', 'clusters', 'update', '--zone', zone, cluster_name, '--release-channel',
        'regular'
    ]
    subprocess.run(cmd, check=True)

    print()
    print('Done')


def create_manager_pool(name):
    return {
        'name': name,
        'initial_node_count': 1,
        'config': {
            'machine_type': 'n1-highmem-4',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'disk_size_gb': 50,
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 20,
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
            'disk_type': 'pd-ssd',
            'labels': {
                'hub.jupyter.org/node-purpose': 'user',
            },
            'taints': [{
                'key': 'hub.jupyter.org/dedicated',
                'value': 'user',
                'effect': NO_SCHEDULE,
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
            'accelerator_type': 'nvidia-tesla-t4',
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
            'disk_type': 'pd-ssd',
            'preemptible': True,
            'taints': [{
                'key': 'k8s.dask.org/dedicated',
                'value': 'worker',
                'effect': NO_SCHEDULE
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
            'accelerator_type': 'nvidia-tesla-t4',
        }]
    return spec


def create_stitcher_pool(name):
    taints = [{
        'key': 'k8s.dask.org/dedicated',
        'value': 'worker',
        'effect': NO_SCHEDULE
    }, {
        'key': 'starmap.org/role',
        'value': 'stitcher',
        'effect': NO_SCHEDULE
    }]
    return {
        'name': name,
        'initial_node_count': 0,
        'config': {
            'machine_type': 'n1-highmem-16',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'disk_size_gb': 1500,
            'disk_type': 'pd-ssd',
            'accelerators': [{
                'accelerator_count': 1,
                'accelerator_type': 'nvidia-tesla-t4'
            }],
            'preemptible': True,
            'taints': taints,
            'labels': {
                'starmap.org/node-purpose': 'stitcher',
            },
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 50,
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
    parser.add_argument('--zone', default='us-central1-f', help='Google Cloud Zone to run the cluster within')
    parser.add_argument('--schema', help='Datajoint schema, used for naming cluster', required=True)

    args = parser.parse_args()  # pylint: disable=invalid-name

    main(args.service_account_cred_file, args.project_id, args.zone, args.schema)
