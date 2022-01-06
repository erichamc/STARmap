#!/usr/bin/env python3
"""Process using to run periodic cleanup."""
import logging
import time

from starmap import pipeline

logger = logging.getLogger(__name__)


def main():
    models = pipeline.get_models()
    gateway = pipeline.create_gateway()
    while True:
        start = time.time()

        # Use a db transaction to be sure only one program attempts
        # to reconcile at a time.
        with models.DaskClusterDetails.connection.transaction:
            reconcile_clusters(models, gateway)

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
        (models.DaskClusterDetails & {"cluster_name": c}).delete()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
