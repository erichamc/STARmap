#!/usr/bin/env python3
"""Pipeline worker that populates tables for a single cluster."""
import atexit
import argparse
import logging
import time

from starmap import pipeline

logger = logging.getLogger(__name__)


def main(cluster_kind):
    schema, models = pipeline.get_schema_and_models()
    gateway = pipeline.create_gateway()
    mgr_to_cleanup = pipeline.DaskClusterManager(cluster_kind, models, gateway)

    # Make sure the mgr is cleaned if there is a problem.
    # This might not be necessary, but there seems to be some way for
    # the normal cleanup not to happen, perhaps if processing is ongoing.
    def cleanup():
        mgr_to_cleanup.shutdown_gracefully()

    atexit.register(cleanup)

    with mgr_to_cleanup as cluster_mgr:
        while True:
            start = time.time()

            logger.info("Scaling cluster")
            cluster_mgr.scale_or_adapt()

            logger.info("Beginning pipeline.populate")
            pipeline.populate(
                schema,
                models,
                cluster_mgr=cluster_mgr,
                reserve=True,
                max_calls=1,
                suppress_exc=True,
            )

            elapsed_sec = time.time() - start
            wait_sec = 60 - elapsed_sec
            if wait_sec > 0:
                logger.info("Waiting %d seconds", int(wait_sec))
                time.sleep(wait_sec)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    choices = pipeline.get_models().DaskCluster().fetch("cluster_kind").tolist()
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
    main(args.cluster)
