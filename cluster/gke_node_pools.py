"""Manage the starmap clusters and node pools.

The dictionaries created in this module correspond to the proto objects in the container API:
https://github.com/googleapis/python-container/blob/master/google/cloud/container_v1/proto/cluster_service.proto
"""
from google.cloud import container

NO_SCHEDULE = container.NodeTaint.Effect.NO_SCHEDULE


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
