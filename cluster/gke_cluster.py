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

import gke_node_pools

NO_SCHEDULE = container.NodeTaint.Effect.NO_SCHEDULE


class GkeStartupError(Exception):
    """Exception raised when cluster does not start up."""


def main(service_account_cred_file, project_id, zone, schema):
    """Manage the starmap clusters and node pools."""

    schema_normalized = schema.replace("_", "-")
    cluster_name = f"starmap-{schema_normalized}"

    client = container.ClusterManagerClient.from_service_account_file(
        service_account_cred_file
    )

    pool_configs = [
        gke_node_pools.create_manager_pool("manager-pool"),
        gke_node_pools.create_user_pool("jhub-user-pool-small", "n1-highmem-4"),
        gke_node_pools.create_user_pool("jhub-user-pool-large", "n1-highmem-32"),
        gke_node_pools.create_user_pool(
            "jhub-user-pool-large-gpu", "n1-highmem-32", accelerators=2
        ),
        gke_node_pools.create_user_pool("jhub-user-pool-xlarge", "n1-highmem-96"),
        gke_node_pools.create_user_pool(
            "jhub-user-pool-xlarge-gpu", "n1-highmem-96", accelerators=4
        ),
        gke_node_pools.create_worker_pool("wrkr-cpu-lg", "n1-highmem-32", max_count=20),
        gke_node_pools.create_worker_pool("wrkr-cpu-sm", "n1-highmem-4", max_count=200),
        gke_node_pools.create_worker_pool(
            "wrkr-gpu", "n1-highmem-4", accelerators=1, max_count=200
        ),
        gke_node_pools.create_worker_pool(
            "wrkr-gpu-big", "n1-highmem-8", accelerators=1, max_count=350
        ),
        gke_node_pools.create_stitcher_pool(
            "wrkr-stitch", "n1-highmem-16", max_count=20
        ),
        gke_node_pools.create_igneous_pool("igneous", "n1-highcpu-16", max_count=800),
    ]

    print("Creating cluster")
    cluster_config = {
        "name": cluster_name,
        "initial_cluster_version": "1.17",
        "release_channel": {"channel": container.ReleaseChannel.Channel.REGULAR},
        "node_pools": pool_configs,
        "ip_allocation_policy": {
            "use_ip_aliases": True,
            "create_subnetwork": True,
        },
    }
    client.create_cluster(project_id=project_id, zone=zone, cluster=cluster_config)

    for i in range(60):
        if i:
            time.sleep(10)
            print("...waiting")
        cluster = client.get_cluster(
            project_id=project_id, zone=zone, cluster_id=cluster_name
        )
        if cluster.status == container.Cluster.Status.RUNNING:
            print("...created successfully")
            break
    else:
        raise GkeStartupError(
            "Timed out waiting for cluster %s in state: %s"
            % (cluster_name, cluster.status)
        )

    print()
    print(
        f"To fetch credentials for this cluster, run:\ngcloud container clusters get-credentials --zone {zone} {cluster_name}"
    )
    print()
    print("Done")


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

    args = parser.parse_args()  # pylint: disable=invalid-name

    main(args.service_account_cred_file, args.project_id, args.zone, args.schema)
