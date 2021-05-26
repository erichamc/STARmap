#!/usr/bin/env python3
"""Pipeline worker that populates tables for a single cluster."""
import argparse
import logging
import time

from starmap import pipeline

logger = logging.getLogger(__name__)


def main(cluster_name):

    schema, models = pipeline.get_schema_and_models()
    table_info = pipeline.sorted_table_info(schema, models)

    while True:
        logger.info("Beginning populate loop for cluster %s", cluster_name)
        start = time.time()
        pipeline.populate(
            models,
            table_info,
            cluster_name,
            reserve_jobs=True,
            max_calls=1,
            suppress_exceptions=True,
        )
        elapsed_sec = time.time() - start
        wait_sec = 60 - elapsed_sec
        if wait_sec > 0:
            logger.info("Waiting %d seconds", int(wait_sec))
            time.sleep(wait_sec)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    choices = pipeline.get_models().DaskCluster().fetch("cluster_name").tolist()
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cluster",
        choices=choices,
        required=True,
        help="Name of cluster to use",
    )
    args = parser.parse_args()
    main(args.cluster)
