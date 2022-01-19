#!/usr/bin/env python3
"""Process using to run periodic cleanup."""
import argparse
import errno
import logging
import json
import os
import signal
import time
from functools import wraps

import kubernetes

from starmap import pipeline

logger = logging.getLogger(__name__)


class TimeoutError(Exception):
    pass


def timeout(seconds=5, error_message=os.strerror(errno.ETIME)):
    def decorator(func):
        def _handle_timeout(signum, frame):
            raise TimeoutError(error_message)

        @wraps(func)
        def wrapper(*args, **kwargs):
            signal.signal(signal.SIGALRM, _handle_timeout)
            signal.alarm(seconds)
            try:
                result = func(*args, **kwargs)
            finally:
                signal.alarm(0)
            return result

        return wrapper

    return decorator


@timeout(5)
def connect(gateway, cluster_name):
    return gateway.connect(cluster_name)


@timeout(5)
def get_client(cluster):
    return cluster.get_client()


def main(disable_deadlock_handler):
    schema, models = pipeline.get_schema_and_models()
    gateway = pipeline.create_gateway()
    while True:
        start = time.time()

        reconcile_clusters(models, gateway)
        update_upcoming_work(schema, models)
        if not disable_deadlock_handler:
            unstick_clusters(gateway)

        elapsed_sec = time.time() - start
        wait_sec = 300 - elapsed_sec
        if wait_sec > 0:
            logger.info("Waiting %d seconds", int(wait_sec))
            time.sleep(wait_sec)


def reconcile_clusters(models, gateway):
    """Correct any drift in the dask cluster book-keeping.

    Sometimes the db models and the dask gateway get out of sync in
    what dask cluster are known to be running.  This can happen when
    upgrading starmap_runners, even though every attempt is made to
    clean them up properly.
    """
    gateway_clusters = set([c.name for c in gateway.list_clusters()])

    dask_clusters = [
        c["cluster_name"] for c in models.DaskClusterDetails() if c["cluster_name"]
    ]
    dask_clusters = set(dask_clusters)

    extra_gateway = gateway_clusters - dask_clusters
    logging.info("Extra gateway clusters: %s", extra_gateway)
    for c in extra_gateway:
        gateway.stop_cluster(c)

    extra_dask = dask_clusters - gateway_clusters
    logging.info("Extra dask clusters: %s", extra_dask)
    for c in extra_dask:
        (models.DaskClusterDetails & {"cluster_name": c}).delete_quick()


def update_upcoming_work(schema, models):
    """Insert upcoming work metadata into schema."""
    join = os.environ.get("DASK_TABLE_JOIN", {})
    if join:
        join = json.loads(join)
        join = join["join_data"]
        join = {e["table"]: e["kind"] for e in join}

    table_names = pipeline.get_sorted_computed_tables(schema, models)
    work = []
    for order, table_name in enumerate(table_names):
        table = getattr(models, table_name)
        query = table()._jobs_to_do([]) - table()
        num_jobs = len(query)
        work.append(
            {
                "order": order,
                "table_name": table_name,
                "cluster_kind": join.get(table_name),
                "num_jobs": num_jobs,
            }
        )

    logger.info("Upcoming work: %s", work)
    models.UpcomingWork.delete_quick()
    models.UpcomingWork.insert(work)


def unstick_clusters(gateway, min_cpu=3):
    """Detects and fixes deadlocked clusters."""
    for report in gateway.list_clusters():
        try:
            unstick_cluster(gateway, report.name, min_cpu)
        except (ValueError, TimeoutError):
            logger.info(f"%s not reachable", report.name)


def unstick_cluster(gateway, cluster_name, min_cpu):
    """Detects and fixes a deadlocked cluster."""
    logger.info("Unsticking cluster: %s", cluster_name)

    logger.info(" making an initial connection")
    cluster = connect(gateway, cluster_name)
    logger.info(" connected")
    with get_client(cluster) as client:
        logger.info(" client1")
        if not len(client.processing()):
            return

    for i in range(2):
        if i:
            time.sleep(30)
        logger.info(" getting cpu")
        cpu = get_cpu(gateway, cluster_name)
        logger.info(" cpu: %s", cpu)
        if cpu > min_cpu:
            logger.info(" cluster ok")
            return

    logger.info("  looking for busy pod")
    busy_pod = get_busy_pod(gateway, cluster_name)
    logger.info(" killing busy pod: %s", busy_pod)
    kill_pod(busy_pod)


def get_cpu(gateway, cluster_name):
    """Returns average CPU per worker for a cluster."""
    logger.info(" making connection for cpu")
    cluster = connect(gateway, cluster_name)
    logger.info(" connected")
    with get_client(cluster) as client:
        logger.info(" getting scheduler info")
        scheduler_info = client.scheduler_info()
        logger.info(" done")
    workers = scheduler_info["workers"]
    return sum(v["metrics"]["cpu"] for v in workers.values()) / len(workers)


def get_busy_pod(gateway, cluster_name):
    """Returns the highest occupancy pod for a cluster."""
    logger.info(" making connection for busy")
    cluster = connect(gateway, cluster_name)
    with get_client(cluster) as client:
        logger.info(" getting processing")
        processing = client.processing()
        logger.info(" getting scheduler info")
        scheduler_info = client.scheduler_info()
        logger.info(" done")

    high = -1
    high_worker = None
    for worker, tasks in processing.items():
        ntasks = len(tasks)
        if ntasks > high:
            high = ntasks
            high_worker = worker

    if high_worker is None:
        return None

    workers = scheduler_info["workers"]
    return workers[high_worker]["id"]


def kill_pod(pod_name, namespace="starmap"):
    """Deletes a pod."""
    kubernetes.config.load_incluster_config()
    with kubernetes.client.ApiClient() as api_client:
        k8s_api = kubernetes.client.CoreV1Api(api_client)
        k8s_api.delete_namespaced_pod(pod_name, namespace)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--disable-deadlock-handler",
        action="store_true",
        help="Turn off cluster deadlock handler",
    )
    args = parser.parse_args()
    main(args.disable_deadlock_handler)
