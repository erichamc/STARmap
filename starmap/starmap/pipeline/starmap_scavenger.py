#!/usr/bin/env python3
"""Process using to run periodic cleanup."""
import logging
import json
import os
import time

from starmap import pipeline

logger = logging.getLogger(__name__)


def main():
    schema, models = pipeline.get_schema_and_models()
    gateway = pipeline.create_gateway()
    while True:
        start = time.time()

        reconcile_clusters(models, gateway)
        update_upcoming_work(schema, models)

        elapsed_sec = time.time() - start
        wait_sec = 60 - elapsed_sec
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


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
