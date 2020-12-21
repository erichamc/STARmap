#!/usr/bin/env python3
"""Pipeline worker that populates keys for a single cluster."""
import argparse
import inspect

import logging
import time

from starmap import dask_cluster_mgr, pipeline

logger = logging.getLogger(__name__)


def main(cluster_name):
    models = pipeline.get_models()

    # The following evaluate to restrictions for the StitchRound table.  Depending
    # on which algorithm is used, a different dask cluster is used.
    adjacent = lambda: models.StitchParams() & {'algorithm': 'adjacent'}
    terastitch = lambda: models.StitchParams() & {'algorithm': 'terastitch'}

    table_data = (models.DaskClusterTableJoin & {'cluster_name': cluster_name}).fetch(as_dict=True)

    mgr = None
    if cluster_name != 'local':
        mgr = dask_cluster_mgr.ClusterManager(models=models)
        dask_cluster = mgr.get_or_create_cluster(cluster_name)
        mgr.adapt_cluster(cluster_name, min_workers=0)

    while True:
        logger.info('Beginning populate loop for cluster %s', cluster_name)
        start = time.time()
        if mgr:
            dask_cluster = mgr.get_or_create_cluster(cluster_name)
            logger.info('Getting client')
            dask_cluster.get_client()  # Needed to make cluster the default for subsequent dask work.
        for table_dct in table_data:
            stitch_algorithm = table_dct.get('stitch_algorithm')
            table = getattr(models, table_dct['table_name'])
            try:
                if stitch_algorithm:
                    restrict = models.StitchParams() & {'algorithm': stitch_algorithm}
                    logger.info('populating %s with restrict\n%s', table.table_name, restrict)
                    error_list = table.populate(restrict, reserve_jobs=True)
                else:
                    logger.info('populating %s', table.table_name)
                    error_list = table.populate(reserve_jobs=True)
            except Exception as err:
                logger.error('Exception during populate call for table %s: %s', table.table_name, err)
            else:  # No exception thrown
                if error_list:
                    logger.error('Errors during populate call for table %s: %s', table.table_name, error_list)
                else:
                    logger.info('Successful populate call for table %s', table.table_name)
        elapsed_sec = time.time() - start
        wait_sec = 60 - elapsed_sec
        if wait_sec > 0:
            logger.info('Waiting %d seconds', int(wait_sec))
            time.sleep(wait_sec)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    models = pipeline.get_models()
    choices = [name for name in dir(models) if inspect.isclass(getattr(models, name))]
    parser = argparse.ArgumentParser()  # pylint: disable=invalid-name
    parser.add_argument('--cluster', type=str, choices=choices, required=True, help='Name of cluster to use')
    args = parser.parse_args()
    main(args.cluster)
