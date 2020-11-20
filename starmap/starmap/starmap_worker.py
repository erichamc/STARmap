#!/usr/bin/env python3
"""Pipeline worker that populates keys for a single cluster."""

import argparse

import logging
import time

from starmap import dask_cluster_mgr, pipeline
from starmap.dask_clusters import Cluster, CLUSTER_MAX

logger = logging.getLogger(__name__)


def main(cluster):
    models = pipeline.get_models()

    # models.Normalize: Cluster.LOCAL,
    # models.NormalizeRound: Cluster.CPU_8_180,
    # models.NormalizeDone: Cluster.LOCAL,

    # The following evaluate to restrictions for the StitchRound table.  Depending
    # on which algorithm is used, a different dask cluster is used.
    adjacent = lambda: models.StitchParams() & {'algorithm': 'adjacent'}
    terastitch = lambda: models.StitchParams() & {'algorithm': 'terastitch'}

    table_map = {
        models.Acquisition: Cluster.LOCAL,
        models.AcquisitionRoundMetadata: Cluster.LOCAL,
        models.TiffStack: Cluster.LOCAL,
        models.TiffStackRound: Cluster.GPU_20,
        models.Preprocess: Cluster.LOCAL,
        models.PreprocessRound: Cluster.GPU_20,
        models.Stitch: Cluster.LOCAL,
        models.StitchRound: {
            Cluster.IO: adjacent,
            Cluster.STITCH: terastitch
        },
        models.StitchRoundConvert: Cluster.IO,
        models.StitchRoundViz: Cluster.LOCAL,
        models.StitchDone: Cluster.LOCAL,
        models.StitchViz: Cluster.LOCAL,
        models.RegisterCalcStain: Cluster.LOCAL,
        models.RegisterCalcStainRound: Cluster.GPU_20,
        models.RegisterCalcComb: Cluster.GPU_20,
        models.RegisterFull: Cluster.LOCAL,
        models.RegisterFullRound: Cluster.LOCAL,
        models.RegisterShift: Cluster.LOCAL,
        models.RegisterShiftRound: Cluster.GPU_90,
        models.RegisterShiftRoundViz: Cluster.LOCAL,
        models.RegisterDone: Cluster.LOCAL,
        models.RegisterViz: Cluster.LOCAL,
        models.Normalize: Cluster.LOCAL,
        models.NormalizeRound: Cluster.CPU_8_180,
        models.NormalizeDone: Cluster.LOCAL,
        models.NormalizeViz: Cluster.LOCAL,
        models.Featurize: Cluster.CPU_8_180,
        models.GeneViz: Cluster.CPU_8_180,
        models.NucleusSegment: Cluster.GPU_90,
        models.CellSegment: Cluster.GPU_90,
        models.CellExpand: Cluster.CPU_2_20,
        models.SegmentViz: Cluster.LOCAL,
        models.ConvexHull: Cluster.CPU_2_20,
        models.FeatureHullJoin: Cluster.LOCAL,
        models.Analyze: Cluster.GPU_90,
    }

    table_list = []
    for table, value in table_map.items():
        if isinstance(value, dict) and cluster in value:
            table_list.append((table, value[cluster]))
        elif value == cluster:  # value is a cluster enum
            table_list.append(table)

    if cluster != Cluster.LOCAL:
        max_workers = CLUSTER_MAX[cluster]
        mgr = dask_cluster_mgr.ClusterManager()
        dask_cluster = mgr.get_or_create_cluster(cluster.value)
        logger.info('Adapting')
        dask_cluster.adapt(1, max_workers)
        logger.info('Getting client')
        dask_cluster.get_client()  # Needed to make cluster the default for subsequent dask work.

    while True:
        logger.info('Beginning populate loop for cluster %s', cluster)
        start = time.time()
        for table in table_list:
            if isinstance(table, tuple):
                table, restrict_fn = table
                restrict = restrict_fn()
                logger.info('populating %s with restrict\n%s', table.table_name, restrict)
                error_list = table.populate(restrict, reserve_jobs=True)
            else:
                logger.info('populating %s', table.table_name)
                error_list = table.populate(reserve_jobs=True)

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
