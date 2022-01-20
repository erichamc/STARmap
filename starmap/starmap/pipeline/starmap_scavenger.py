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


def timeout(seconds=15, error_message=os.strerror(errno.ETIME)):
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


@timeout()
def connect(cluster_name):
    time.sleep(1)
    logger.info(" creating gateway")
    gateway = pipeline.create_gateway()
    logger.info(" connecting to %s", cluster_name)
    cluster = gateway.connect(cluster_name)
    logger.info(" connected")
    return cluster


@timeout()
def list_clusters():
    time.sleep(1)
    logger.info(" creating gateway")
    gateway = pipeline.create_gateway()
    logger.info(" listing clusters")
    cluster = gateway.list_clusters()
    logger.info(" listed clusters")
    return cluster


@timeout()
def stop_cluster(gateway, cluster_name):
    time.sleep(1)
    logger.info(" stopping %s", cluster_name)
    cluster = gateway.stop_cluster(cluster_name)
    logger.info(" stopped")
    return cluster


@timeout()
def get_client(cluster):
    time.sleep(1)
    logger.info(" getting client")
    client = cluster.get_client()
    logger.info(" got client")
    return client


@timeout()
def get_processing(client):
    time.sleep(1)
    logger.info(" getting processing")
    processing = client.processing()
    logger.info(" got processing")
    return processing


@timeout()
def get_scheduler_info(client):
    time.sleep(1)
    logger.info(" getting scheduler_info")
    info = client.scheduler_info()
    logger.info(" got scheduler_info")
    return info


def main(disable_deadlock_handler):
    schema, models = pipeline.get_schema_and_models()
    while True:
        start = time.time()

        reconcile_clusters(models)
        update_upcoming_work(schema, models)
        if not disable_deadlock_handler:
            unstick_clusters()

        elapsed_sec = time.time() - start
        wait_sec = 300 - elapsed_sec
        if wait_sec > 0:
            logger.info("Waiting %d seconds", int(wait_sec))
            time.sleep(wait_sec)


def reconcile_clusters(models):
    """Correct any drift in the dask cluster book-keeping.

    Sometimes the db models and the dask gateway get out of sync in
    what dask cluster are known to be running.  This can happen when
    upgrading starmap_runners, even though every attempt is made to
    clean them up properly.
    """
    gateway_clusters = set([c.name for c in list_clusters()])

    dask_clusters = [
        c["cluster_name"] for c in models.DaskClusterDetails() if c["cluster_name"]
    ]
    dask_clusters = set(dask_clusters)

    extra_gateway = gateway_clusters - dask_clusters
    logger.info("Extra gateway clusters: %s", extra_gateway)
    gateway = pipeline.create_gateway()
    for c in extra_gateway:
        stop_cluster(gateway, c)

    extra_dask = dask_clusters - gateway_clusters
    logger.info("Extra dask clusters: %s", extra_dask)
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


def unstick_clusters(min_cpu=5):
    """Detects and fixes deadlocked clusters."""
    for report in list_clusters():
        try:
            unstick_cluster(report.name, min_cpu)
        except (ValueError, TimeoutError) as err:
            logger.info("%s not reachable: %s", report.name, err)


def unstick_cluster(cluster_name, min_cpu):
    """Detects and fixes a deadlocked cluster."""
    logger.info("Unsticking cluster: %s", cluster_name)

    logger.info(" checking if cluster is live")
    cluster = connect(cluster_name)
    with get_client(cluster) as client:
        cnt = sum(len(v) for v in get_processing(client).values())
        if cnt == 0:
            logging.info(" no tasks processing")
            return

    for i in range(2):
        if i:
            time.sleep(30)
        if cpu_ok(cluster_name, min_cpu):
            logger.info(" cluster ok")
            return

    busy_pod = get_busy_pod(cluster_name)
    kill_pod(cluster_name, busy_pod)


def cpu_ok(cluster_name, min_cpu):
    """Returns average CPU per worker for a cluster."""
    logger.info(" getting cpu")
    cluster = connect(cluster_name)
    with get_client(cluster) as client:
        scheduler_info = get_scheduler_info(client)
    workers = scheduler_info["workers"]
    cpu_all = [v["metrics"]["cpu"] for v in workers.values()]
    logging.info(" cpu: %s", cpu_all)
    return any([c > min_cpu for c in cpu_all])


def get_busy_pod(cluster_name):
    """Returns the highest occupancy pod for a cluster."""
    logger.info(" getting busy pod")
    cluster = connect(cluster_name)
    with get_client(cluster) as client:
        processing = get_processing(client)
        scheduler_info = get_scheduler_info(client)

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
    logger.info(" killing busy pod: %s", pod_name)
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
