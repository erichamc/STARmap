"""Create and manage starmap node pools.

The dictionaries created in this module correspond to the proto objects in the container API:
https://github.com/googleapis/python-container/blob/master/google/cloud/container_v1/proto/cluster_service.proto
"""
import argparse
import time

from google.cloud import container_v1beta1 as container

NO_SCHEDULE = container.NodeTaint.Effect.NO_SCHEDULE


class GkeNodePoolError(Exception):
    """Error occurred while starting up a node pool."""


def main(
    service_account_cred_file,
    project_id,
    zone,
    schema,
    pool_type,
    name,
    machine_type,
    accelerators,
    max_count=None,
):
    """Manage the starmap clusters and node pools."""

    schema_normalized = schema.replace("_", "-")
    cluster_name = f"starmap-{schema_normalized}"

    if pool_type == "user":
        assert max_count is None
        node_pool = create_user_pool(name, machine_type, accelerators=accelerators)
    elif pool_type == "worker":
        node_pool = create_worker_pool(
            name, machine_type, accelerators=accelerators, max_count=max_count
        )
    elif pool_type == "stitcher":
        assert accelerators == 0
        node_pool = create_stitcher_pool(name, machine_type, max_count=max_count)
    elif pool_type == "igneous":
        assert accelerators == 0
        node_pool = create_igneous_pool(name, machine_type, max_count=max_count)

    client = container.ClusterManagerClient.from_service_account_file(
        service_account_cred_file
    )

    client.create_node_pool(
        project_id=project_id, zone=zone, cluster_id=cluster_name, node_pool=node_pool
    )

    print("Creating node pool")

    for i in range(60):
        node_pool = client.get_node_pool(
            project_id=project_id, zone=zone, cluster_id=cluster_name, node_pool_id=name
        )

        if node_pool.status == container.NodePool.Status.RUNNING:
            print("...created successfully")
            break

        if node_pool.status == container.NodePool.Status.ERROR:
            conditions = "\n".join(
                condition.message for condition in node_pool.conditions
            )
            raise GkeNodePoolError(
                "Error waiting for node pool %s with conditions:\n%s"
                % (name, conditions)
            )

        time.sleep(10)
        print("... waiting: %s" % node_pool.status)

    else:
        raise GkeNodePoolError(
            "Timed out waiting for node pool %s in state: %s" % (name, node_pool.status)
        )

    print()
    print("Done")


def create_manager_pool(name):
    return {
        "name": name,
        "initial_node_count": 1,
        "config": {
            "machine_type": "n1-highmem-4",
            "oauth_scopes": ["https://www.googleapis.com/auth/devstorage.full_control"],
            "disk_size_gb": 50,
            "image_type": "cos",
        },
        "autoscaling": {
            "enabled": True,
            "min_node_count": 0,
            "max_node_count": 20,
        },
    }


def create_user_pool(name, machine_type, accelerators=0):
    spec = {
        "name": name,
        "initial_node_count": 0,
        "config": {
            "machine_type": machine_type,
            "oauth_scopes": ["https://www.googleapis.com/auth/devstorage.full_control"],
            "disk_size_gb": 200,
            "disk_type": "pd-ssd",
            "image_type": "cos",
            "labels": {
                "hub.jupyter.org/node-purpose": "user",
            },
            "taints": [
                {
                    "key": "hub.jupyter.org/dedicated",
                    "value": "user",
                    "effect": NO_SCHEDULE,
                }
            ],
        },
        "autoscaling": {
            "enabled": True,
            "min_node_count": 0,
            "max_node_count": 5,
        },
    }
    if accelerators:
        spec["config"]["accelerators"] = [
            {
                "accelerator_count": accelerators,
                "accelerator_type": "nvidia-tesla-t4",
            }
        ]
    return spec


def create_worker_pool(name, machine_type, accelerators=0, max_count=10):
    spec = {
        "name": name,
        "initial_node_count": 0,
        "config": {
            "machine_type": machine_type,
            "oauth_scopes": ["https://www.googleapis.com/auth/devstorage.full_control"],
            "disk_size_gb": 200,
            "disk_type": "pd-ssd",
            "image_type": "cos",
            "preemptible": True,
            "taints": [
                {
                    "key": "k8s.dask.org/dedicated",
                    "value": "worker",
                    "effect": NO_SCHEDULE,
                }
            ],
        },
        "autoscaling": {
            "enabled": True,
            "min_node_count": 0,
            "max_node_count": max_count,
        },
    }

    if accelerators:
        spec["config"]["accelerators"] = [
            {
                "accelerator_count": accelerators,
                "accelerator_type": "nvidia-tesla-t4",
            }
        ]
    return spec


def create_igneous_pool(name, machine_type, max_count):
    return {
        "name": name,
        "initial_node_count": 1,
        "config": {
            "machine_type": machine_type,
            "disk_size_gb": 10,
            "oauth_scopes": [
                "https://www.googleapis.com/auth/compute",
                "https://www.googleapis.com/auth/devstorage.full_control",
                "https://www.googleapis.com/auth/taskqueue",
                "https://www.googleapis.com/auth/logging.write",
                "https://www.googleapis.com/auth/cloud-platform",
                "https://www.googleapis.com/auth/servicecontrol",
                "https://www.googleapis.com/auth/service.management.readonly",
                "https://www.googleapis.com/auth/trace.append",
            ],
            "image_type": "cos",
            "preemptible": True,
            "taints": [
                {"key": "starmap.org/role", "value": "igneous", "effect": "NO_SCHEDULE"}
            ],
            "labels": {
                "starmap.org/node-purpose": "igneous",
            },
        },
        "autoscaling": {
            "enabled": True,
            "min_node_count": 1,
            "max_node_count": max_count,
        },
    }


def create_stitcher_pool(name, machine_type, max_count):
    taints = [
        {"key": "k8s.dask.org/dedicated", "value": "worker", "effect": NO_SCHEDULE},
        {"key": "starmap.org/role", "value": "stitcher", "effect": NO_SCHEDULE},
    ]
    return {
        "name": name,
        "initial_node_count": 0,
        "config": {
            "machine_type": machine_type,
            "oauth_scopes": ["https://www.googleapis.com/auth/devstorage.full_control"],
            "disk_size_gb": 5000,
            "image_type": "cos",
            "accelerators": [
                {"accelerator_count": 1, "accelerator_type": "nvidia-tesla-t4"}
            ],
            "preemptible": True,
            "taints": taints,
            "labels": {
                "starmap.org/node-purpose": "stitcher",
            },
        },
        "autoscaling": {
            "enabled": True,
            "min_node_count": 0,
            "max_node_count": max_count,
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()  # pylint: disable=invalid-name

    parser.add_argument(
        "--service_account_cred_file",
        type=str,
        help="Path to json file containing service account credentials.",
    )

    parser.add_argument(
        "--project_id",
        default="starmap-251322",
        help="Google Cloud Project ID to run the cluster under",
    )
    parser.add_argument(
        "--zone",
        default="us-central1-f",
        help="Google Cloud Zone to run the cluster within",
    )
    parser.add_argument(
        "--schema", help="Datajoint schema, used for naming cluster", required=True
    )

    parser.add_argument("--name", help="Name given to the node pool", required=True)
    parser.add_argument(
        "--machine_type", help="Machine type to use in the node pool", required=True
    )
    parser.add_argument(
        "--accelerators", type=int, default=0, help="Number of GPUs per machine"
    )
    parser.add_argument(
        "--max_count", type=int, help="Maximum number of machines in the node pool"
    )
    parser.add_argument(
        "--pool_type",
        type=str,
        choices=["user", "worker", "stitcher", "igneous"],
        required=True,
    )

    args = parser.parse_args()  # pylint: disable=invalid-name
    main(
        args.service_account_cred_file,
        args.project_id,
        args.zone,
        args.schema,
        args.pool_type,
        args.name,
        args.machine_type,
        args.accelerators,
        args.max_count,
    )
