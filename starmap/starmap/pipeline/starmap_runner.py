#!/usr/bin/env python3
"""Pipeline worker that populates tables for a single cluster."""
import argparse
import logging
import time

from starmap import pipeline

logger = logging.getLogger(__name__)


def main(cluster_kind):
    schema, models = pipeline.get_schema_and_models()
    gateway = pipeline.create_gateway()
    with pipeline.DaskClusterManager(cluster_kind, gateway, models) as cluster_mgr:
        while True:
            logger.info("Beginning populate loop for cluster %s", cluster_kind)
            start = time.time()
            try:
                pipeline.populate(
                    schema,
                    models,
                    cluster_mgr=cluster_mgr,
                    reserve=True,
                    max_calls=1,
                    suppress_exc=True,
                )
            except Exception as exc:
                logger.error("populate call raised exception: %s", exc)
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
