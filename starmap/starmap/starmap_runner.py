#!/usr/bin/env python3
"""Pipeline worker that populates keys for a single cluster."""

import argparse

import logging
import time

from starmap import dask_cluster_mgr, pipeline
from starmap.dask_clusters import Cluster

logger = logging.getLogger(__name__)


def main(cluster):
    models = pipeline.get_models()

    # The following evaluate to restrictions for the StitchRound table.  Depending
    # on which algorithm is used, a different dask cluster is used.
    adjacent = lambda: models.StitchParams() & {'algorithm': 'adjacent'}
    terastitch = lambda: models.StitchParams() & {'algorithm': 'terastitch'}

    table_map = {
        models.Acquisition: Cluster.LOCAL,
        models.AcquisitionRoundMetadata: Cluster.LOCAL,
        models.RawDataQaRound: Cluster.CPU_2_20,
        models.TiffStackRound: Cluster.GPU_10,
        models.PreprocessRound: Cluster.GPU_10,
        models.StitchRound: {
            Cluster.IO: adjacent,
            Cluster.STITCH: terastitch
        },
        models.StitchRoundConvert: Cluster.IO,
        models.StitchRoundViz: Cluster.LOCAL,
        models.StitchConvertDone: Cluster.LOCAL,
        models.StitchDone: Cluster.LOCAL,
        models.StitchViz: Cluster.LOCAL,
        models.RegisterStainRound: Cluster.GPU_20,
        models.RegisterComb: Cluster.GPU_20,
        models.RegisterFullRound: Cluster.LOCAL,
        models.RegisterShiftRound: Cluster.GPU_20,
        models.RegisterShiftRoundViz: Cluster.LOCAL,
        models.RegisterDone: Cluster.LOCAL,
        models.RegisterViz: Cluster.LOCAL,
        models.NormalizeRound: Cluster.CPU_8_180,
        models.NormalizeDone: Cluster.LOCAL,
        models.NormalizeViz: Cluster.LOCAL,
        models.Featurize: Cluster.CPU_8_180,
        models.GeneViz: Cluster.CPU_8_180,
        models.NucleusSegment: Cluster.MXNET_40,
        models.CellSegment: Cluster.MXNET_40,
        models.CellExpand: Cluster.GPU_10,
        models.SegmentViz: Cluster.LOCAL,
        models.ConvexHull: Cluster.CPU_2_20,
        models.FeatureSegmentJoin: Cluster.CPU_2_20,
        models.Analyze: Cluster.GPU_40,
    }

    table_list = []
    for table, value in table_map.items():
        if isinstance(value, dict) and cluster in value:
            table_list.append((table, value[cluster]))
        elif value == cluster:  # value is a cluster enum
            table_list.append(table)

    mgr = None
    if cluster != Cluster.LOCAL:
        mgr = dask_cluster_mgr.ClusterManager()
        dask_cluster = mgr.get_or_create_cluster(cluster.value)
        mgr.adapt_cluster(cluster.value, min_workers=0)

    while True:
        logger.info('Beginning populate loop for cluster %s', cluster)
        start = time.time()
        if mgr:
            dask_cluster = mgr.get_or_create_cluster(cluster.value)
            logger.info('Getting client')
            dask_cluster.get_client()  # Needed to make cluster the default for subsequent dask work.
        for table in table_list:
            try:
                if isinstance(table, tuple):
                    table, restrict_fn = table
                    restrict = restrict_fn()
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
    parser = argparse.ArgumentParser()  # pylint: disable=invalid-name
    parser.add_argument('--cluster', type=Cluster, choices=Cluster, required=True, help='Name of cluster to use')
    args = parser.parse_args()
    main(args.cluster)
