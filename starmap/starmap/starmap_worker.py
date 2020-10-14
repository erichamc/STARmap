#!/usr/bin/env python3
"""Pipeline worker that populates keys for a single cluster."""

import argparse
import logging
import time

import datajoint as dj

from starmap import dask_clusters, thick_models

logger = logging.getLogger(__name__)


def main(cluster_name):
    models = thick_models.get_models()

    cluster_map = {
        'gpu-20': {
            'max': 400,
            'tables': [models.PreprocessRound],
        },
        'stitch': {
            'max': 20,
            'tables': [models.StitchRound],
        }
    }

    cluster_info = cluster_map[cluster_name]

    mgr = dask_clusters.ClusterManager()
    try:
        mgr.get_client(cluster_name)
    except dj.DataJointError:
        cluster = mgr.create_cluster(cluster_name)
        cluster.adapt(0, cluster_info['max'])
        cluster.get_client()

    while True:
        logger.info('Beginning populate loop for cluster %s', cluster_name)
        table_list = cluster_info['tables']
        start = time.time()
        for table in table_list:
            logger.info('populating %s', table.table_name)
            error_list = table.populate(reserve_jobs=True)
            if error_list:
                logger.info('Errors during populate call for table %s: %s', table.table_name, error_list)
            else:
                logger.info('Successful populate call for table %s', table.table_name)
        elapsed_sec = time.time() - start
        wait_sec = 60 - elapsed_sec
        if wait_sec > 0:
            logger.info('Waiting %s seconds', wait_sec)
            time.sleep(wait_sec)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()  # pylint: disable=invalid-name
    parser.add_argument('--cluster_name',
                        type=str,
                        choices=dask_clusters.CLUSTER_OPTIONS,
                        help='Name of cluster to use')
    args = parser.parse_args()
    main(args.cluster_name)
