#!/usr/bin/env python3
"""Pipeline worker that populates keys for a single cluster."""
import argparse
import logging
import time

import dask

from starmap import dask_cluster_mgr, pipeline

logger = logging.getLogger(__name__)


def main(cluster_name):
    # Hint to dask that certain functions are long-running.  That way, the dask scheduler
    # can factor that knowledge in immediately, rather than having to wait on a measurement
    # after the first run of that function to complete.
    dask.config.config["distributed"]["scheduler"]["default-task-durations"][
        "segment_chunk"
    ] = "1h"

    models = pipeline.get_models()

    while True:
        logger.info("Beginning populate loop for cluster %s", cluster_name)
        start = time.time()
        if cluster_name != "local":
            mgr = dask_cluster_mgr.ClusterManager(models=models)
            dask_cluster = mgr.get_or_create_cluster(cluster_name)
            logger.info("Setting dask client")
            dask_cluster.get_client()  # Needed to make cluster the default for subsequent dask work.
        table_data = (
            models.DaskClusterTableJoin & {"cluster_name": cluster_name}
        ).fetch(as_dict=True)
        for table_dct in table_data:
            run = (models.DaskCluster & {"cluster_name": cluster_name}).fetch1("run")
            if not run:
                break

            stitch_algorithm = table_dct.get("stitch_algorithm")
            table = getattr(models, table_dct["table_name"])
            try:
                if stitch_algorithm:
                    restrict = (
                        models.StitchParams() & {"algorithm": stitch_algorithm}
                    ).fetch("KEY")
                    logger.info(
                        "populating %s with restrict\n%s", table.table_name, restrict
                    )
                    error_list = table.populate(restrict, reserve_jobs=True)
                else:
                    logger.info("populating %s", table.table_name)
                    error_list = table.populate(reserve_jobs=True)
            except Exception as err:
                logger.error(
                    "Exception during populate call for table %s: %s",
                    table.table_name,
                    err,
                )
            else:  # No exception thrown
                if error_list:
                    logger.error(
                        "Errors during populate call for table %s: %s",
                        table.table_name,
                        error_list,
                    )
                else:
                    logger.info(
                        "Successful populate call for table %s", table.table_name
                    )
        elapsed_sec = time.time() - start
        wait_sec = 60 - elapsed_sec
        if wait_sec > 0:
            logger.info("Waiting %d seconds", int(wait_sec))
            time.sleep(wait_sec)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    choices = pipeline.get_models().DaskCluster().fetch("cluster_name").tolist()
    parser = argparse.ArgumentParser()  # pylint: disable=invalid-name
    parser.add_argument(
        "--cluster",
        type=str,
        choices=choices,
        required=True,
        help="Name of cluster to use",
    )
    args = parser.parse_args()
    main(args.cluster)
