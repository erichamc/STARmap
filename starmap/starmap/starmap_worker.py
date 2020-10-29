#!/usr/bin/env python3
"""Pipeline worker that populates keys for a single cluster."""

import argparse
import enum
import logging
import time

from starmap import dask_clusters, thick_models

logger = logging.getLogger(__name__)


class Cluster(enum.Enum):
    NONE = 'none'
    IO_PLUS = 'io_plus'
    GPU_20 = 'gpu_20'
    GPU_90 = 'gpu_90'
    CPU_2_20 = 'cpu_2_20'
    CPU_8_180 = 'cpu_8_180'
    STITCH = 'stitch'


CLUSTER_MAX = {
    Cluster.IO_PLUS: 400,
    Cluster.GPU_20: 400,
    Cluster.GPU_90: 400,
    Cluster.CPU_2_20: 100,
    Cluster.CPU_8_180: 100,
    Cluster.STITCH: 50,
}


def main(cluster):
    models = thick_models.get_models()

    table_map = {
        models.Acquisition: Cluster.NONE,
        models.AcquisitionRoundMetadata: Cluster.NONE,
        models.TiffStack: Cluster.NONE,
        models.TiffStackRound: Cluster.IO_PLUS,
        models.Preprocess: Cluster.NONE,
        models.PreprocessRound: Cluster.GPU_20,
        models.Stitch: Cluster.NONE,
        models.StitchRound: {
            ('algorithm', 'adjacent'): Cluster.IO_PLUS,
            ('algorithm', 'terastitch'): Cluster.STITCH,
        },
        models.StitchRoundViz: Cluster.NONE,
        models.StitchDone: Cluster.NONE,
        models.StitchVizLink: Cluster.NONE,
        models.RegisterCalcStain: Cluster.NONE,
        models.RegisterCalcStainRound: Cluster.GPU_20,
        models.RegisterCalcComb: Cluster.CPU_8_180,
        models.RegisterFull: Cluster.NONE,
        models.RegisterFullRound: Cluster.NONE,
        models.RegisterShift: Cluster.NONE,
        models.RegisterShiftRound: Cluster.GPU_20,
        models.RegisterDone: Cluster.NONE,
        models.Normalize: Cluster.NONE,
        models.NormalizeRound: Cluster.CPU_8_180,
        models.NormalizeDone: Cluster.NONE,
        models.Featurize: Cluster.CPU_8_180,
        models.NucleusSegment: Cluster.GPU_90,
        models.CellSegment: Cluster.GPU_90,
        models.CellExpand: Cluster.CPU_2_20,
        models.SegmentVizLink: Cluster.NONE,
        models.ConvexHull: Cluster.CPU_2_20,
        models.Analyze: Cluster.GPU_90,
    }

    table_list = []
    for table, value in table_map.items():
        if isinstance(value, dict):
            for restrict, restrict_cluster in value.items():
                if restrict_cluster == cluster:
                    table_list.append((table, dict([restrict])))
        elif value == cluster:  # value is a cluster enum
            table_list.append(table)

    if cluster != Cluster.NONE:
        max_workers = CLUSTER_MAX[cluster]
        mgr = dask_clusters.ClusterManager()
        dask_cluster = mgr.get_or_create_cluster(cluster.value)
        logger.info('Adapting')
        dask_cluster.adapt(1, max_workers)
        logger.info('Getting client')
        dask_cluster.get_client()  # Needed to make cluster the default for subsequent dask work.

    while True:
        logger.info('Beginning populate loop for cluster %s', cluster)
        start = time.time()
        for table in table_list:
            restrict = {}
            if isinstance(table, tuple):
                table, restrict = table
            logger.info('populating %s with restrict %s', table.table_name, restrict)
            error_list = table.populate(restrict, reserve_jobs=True)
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
