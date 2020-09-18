"""Manage the downsample cluster and node pools.

The dictionaries created in this module correspond to the proto objects in the container API:
https://github.com/googleapis/python-container/blob/master/google/cloud/container_v1/proto/cluster_service.proto
"""
import argparse
import enum
import subprocess
import tempfile
import time

from google.cloud import container


class DownsampleStartupError(Exception):
    """Exception raised when cluster does not start up."""


def main(service_account_cred_file, project_id, zone, cluster_name, create_cluster, pools):
    """Manage the starmap clusters and node pools."""

    pool_configs = [create_manager_pool() create_downsample_pool()]

    client = container.ClusterManagerClient.from_service_account_file(service_account_cred_file)

    print('Creating cluster')
    cluster_config = {
        'name': cluster_name,
        'initial_cluster_version': '1.16',
        'node_pools': pool_configs,
        'ip_allocation_policy': {
            'use_ip_aliases': True,
            'create_subnetwork': True,
        },
    }
    client.create_cluster(cluster_config, project_id=project_id, zone=zone)

    for i in range(60):
        if i:
            time.sleep(10)
            print('...waiting')
        cluster = client.get_cluster(project_id=project_id, zone=zone, cluster_id=cluster_name)
        if cluster.status == container.enums.Cluster.Status.RUNNING:
            print('...created successfully')
            break
    else:
        raise DownsampleStartupError('Timed out waiting for cluster %s in state: %s' %
                                        (cluster_name, cluster.status))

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


def create_manager_pool():
    return {
        'name': 'manager-pool',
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


def create_downsample_pool():
    scopes = [
        'https://www.googleapis.com/auth/compute', 'https://www.googleapis.com/auth/devstorage.full_control',
        'https://www.googleapis.com/auth/taskqueue', 'https://www.googleapis.com/auth/logging.write',
        'https://www.googleapis.com/auth/cloud-platform', 'https://www.googleapis.com/auth/servicecontrol',
        'https://www.googleapis.com/auth/service.management.readonly', 'https://www.googleapis.com/auth/trace.append'
    ]
    taints = [{'key': 'starmap.org/role', 'value': 'igneous', 'effect': 'NO_SCHEDULE'}]
    return {
        'name': 'downsample-pool',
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
    parser.add_argument('--zone', default='us-west1-a', help='Google Cloud Zone to run the cluster within')
    parser.add_argument('--cluster_name', default='starmap-viewer', help='Name of K8s cluster')

    parser.add_argument('--create_cluster', action='store_true', help='If true, also start cluster from scratch')
    parser.add_argument('--pools',
                        nargs='+',
                        choices=Pool.__members__,
                        required=True,
                        help='List of node pools to start up')

    args = parser.parse_args()  # pylint: disable=invalid-name
    args.pools = [Pool[name] for name in args.pools]

    main(args.service_account_cred_file, args.project_id, args.zone, args.cluster_name, args.create_cluster, args.pools)
