"""Startup a new node pool."""
import argparse
import time

from google.cloud import container

NVIDIA_DAEMONSET = ('https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/'
                    'nvidia-driver-installer/cos/daemonset-preloaded.yaml')


class GkeStartupError(Exception):
    """Exception raised when node did not start up."""


def main(service_account_cred_file, project_id, zone, cluster_name):
    """Startup GKE container cluster nodes, including nvidia drivers."""
    node_pool_name = 'dask-worker-pool-stitch'

    taints = [{
        'key': 'k8s.dask.org/dedicated',
        'value': 'worker',
        'effect': 'NO_SCHEDULE'
    }, {
        'key': 'starmap.org/role',
        'value': 'stitcher',
        'effect': 'NO_SCHEDULE'
    }]
    node_pool = {
        'name': node_pool_name,
        'initial_node_count': 0,
        'config': {
            'machine_type': 'n1-highmem-16',
            'oauth_scopes': ['https://www.googleapis.com/auth/devstorage.full_control'],
            'disk_size_gb': 2000,
            'disk_type': 'pd-ssd',
            'accelerators': [{
                'accelerator_count': 1,
                'accelerator_type': 'nvidia-tesla-p100'
            }],
            'preemptible': True,
            'taints': taints,
        },
        'autoscaling': {
            'enabled': True,
            'min_node_count': 0,
            'max_node_count': 10,
        },
    }

    client = container.ClusterManagerClient.from_service_account_file(service_account_cred_file)
    # parent = f'/projects/{project_id}/locations/{zone}/clusters/{cluster_name}'
    client.create_node_pool(node_pool, project_id=project_id, zone=zone, cluster_id=cluster_name)

    for i in range(60):
        if i:
            time.sleep(10)
            print('...waiting')
        #name = f'{parent}/nodePools/{node_pool_name}'
        cluster = client.get_node_pool(project_id=project_id,
                                       zone=zone,
                                       cluster_id=cluster_name,
                                       node_pool_id=node_pool_name)
        if cluster.status == container.enums.Cluster.Status.RUNNING:
            print('...created successfully')
            break
    else:
        raise GkeStartupError('Timed out waiting for cluster %s in state: %s' % (cluster_name, cluster.status))

    print('Node pool created')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()  # pylint: disable=invalid-name

    parser.add_argument('--service_account_cred_file',
                        type=str,
                        help='Path to json file containing service account credentials.')

    parser.add_argument('--project_id',
                        default='starmap-251322',
                        help='Google Cloud Project ID to run the cluster under')
    parser.add_argument('--zone', default='us-central1-c', help='Google Cloud Zone to run the cluster within')
    parser.add_argument('--cluster_name', default='starmap', help='Name to give to new cluster')

    args = parser.parse_args()  # pylint: disable=invalid-name

    main(args.service_account_cred_file, args.project_id, args.zone, args.cluster_name)
