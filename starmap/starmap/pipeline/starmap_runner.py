#!/usr/bin/env python3
"""Pipeline worker that populates tables for a single cluster."""
import argparse
import atexit
import json
import logging
import os
import time

from starmap import pipeline

logger = logging.getLogger(__name__)


class StarMapRunnerError(Exception):
    pass


def main(cluster_kind, dask_clusters, dask_table_join):
    schema, models = pipeline.get_schema_and_models()
    existing_tables = pipeline.get_sorted_computed_tables(schema, models)
    existing_tables = set(existing_tables)
    configured_tables = {e["table"] for e in dask_table_join}
    if existing_tables != configured_tables:
        unconfigured = existing_tables - configured_tables
        extra = configured_tables - existing_tables
        raise StarMapRunnerError(
            "Bad table config.  Unconfigured tables: %s.  Extra tables: %s"
            % (unconfigured, extra)
        )

    cluster_defn = dask_clusters[cluster_kind]
    table_join = {
        e["table"]: (e.get("algo"), e.get("max_calls"), e.get("memory_gb"))
        for e in dask_table_join
        if e["kind"] == cluster_kind
    }

    gateway = pipeline.create_gateway()
    mgr_to_cleanup = pipeline.DaskClusterManager(
        cluster_kind, cluster_defn, table_join, models.DaskClusterDetails, gateway
    )

    # Make sure the mgr is cleaned if there is a problem.
    # This might not be necessary, but there seems to be some way for
    # the normal cleanup not to happen, perhaps if processing is ongoing.
    def cleanup():
        mgr_to_cleanup.shutdown_gracefully()

    atexit.register(cleanup)

    with mgr_to_cleanup as cluster_mgr:
        while True:
            start = time.time()

            # Use a db transaction to be sure only one program attempts
            # to reconcile at a time.
            with models.DaskClusterDetails.connection.transaction:
                reconcile_clusters(models, gateway)

            pipeline.populate(
                schema,
                models,
                cluster_mgr,
                reserve=True,
                suppress_exc=True,
            )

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
    logging.info("Extra gateway clusters: ", extra_gateway)
    for c in extra_gateway:
        gateway.stop_cluster(c)

    extra_dask = dask_clusters - gateway_clusters
    logging.info("Extra dask clusters: ", extra_dask)
    for c in extra_dask:
        (models.DaskClusterDetails & {"cluster_name": c}).delete()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    dask_clusters = os.environ["DASK_CLUSTERS"]
    dask_clusters = json.loads(dask_clusters)
    choices = list(dask_clusters.keys())

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cluster",
        choices=choices,
        required=True,
        help="Name of cluster to use",
    )
    args = parser.parse_args()
    import prometheus_client as prom

    prom.start_http_server(8080)

    dask_table_join = os.environ["DASK_TABLE_JOIN"]
    dask_table_join = json.loads(dask_table_join)
    dask_table_join = dask_table_join["join_data"]
    main(args.cluster, dask_clusters, dask_table_join)
