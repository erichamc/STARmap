"""Configuration of the different types of dask clusters to be managed."""

import numpy as np

from starmap import pipeline


def setup_for_local(schema, models):
    local_cluster = {
        "cluster_name": "local",
        "worker_cores": 0,
        "reserved_cores": 0,
        "worker_memory": 0,
        "num_gpus": 0,
        "affinity_label": None,
        "min_workers": 0,
        "max_workers": 0,
    }
    models.DaskCluster.insert1(local_cluster)

    sorted_table_info = pipeline.sorted_table_info(schema, models)
    joins = [{"cluster_name": "local", "table_name": t} for t in sorted_table_info]
    models.DaskClusterTableJoin.insert(joins)


def setup_for_cloud(models):
    # Data taken 2020/04/10 via `models.DaskCluster.fetch()`, and
    # unused clusters removed.
    cluster = np.array(
        [
            ("cpu-1-6", 1, 1, 8, 0, None, 0, 200),
            ("cpu-1-24", 1, 1, 24, 0, None, 0, 100),
            ("gpu-20", 1, 3, 20, 1, None, 0, 100),
            ("gpu-40", 1, 7, 45, 1, None, 0, 100),
            ("local", 0, 0, 0, 0, None, 0, 0),
            ("mxnet-40", 1, 7, 45, 1, None, 0, 200),
            ("stitch", 1, 15, 90, 1, "stitcher", 0, 20),
        ],
        dtype=[
            ("cluster_name", "O"),
            ("worker_cores", "<i8"),
            ("reserved_cores", "<i8"),
            ("worker_memory", "<i8"),
            ("num_gpus", "<i8"),
            ("affinity_label", "O"),
            ("min_workers", "<i8"),
            ("max_workers", "<i8"),
        ],
    )
    models.DaskCluster.insert(cluster)

    # Data taken 2020/04/10 via `models.DaskClusterTableJoin.fetch()`
    cluster_table_join = np.array(
        [
            ("cpu-1-6", "Analyze", None),
            ("cpu-1-6", "CellExpandConvert", None),
            ("cpu-1-6", "CellSegmentConvert", None),
            ("cpu-1-6", "ConvexHull", None),
            ("cpu-1-6", "FeatureSegmentJoin", None),
            ("cpu-1-6", "FeatureSparseSegmentJoin", None),
            ("cpu-1-6", "Featurize", None),
            ("cpu-1-6", "FeaturizeSparse", None),
            ("cpu-1-6", "NormalizeRound", None),
            ("cpu-1-6", "NucleusSegmentConvert", None),
            ("cpu-1-6", "RawDataQaRound", None),
            ("cpu-1-6", "RegisterConvertRound", None),
            ("cpu-1-6", "StitchRound", "adjacent"),
            ("cpu-1-6", "StitchConvertRound", None),
            ("cpu-1-6", "TiffStackRound", None),
            ("gpu-20", "CellExpand", None),
            ("gpu-20", "RegisterFullRound", None),
            ("gpu-20", "RegisterComb", None),
            ("gpu-20", "RegisterStainRound", None),
            ("gpu-40", "PreprocessRound", None),
            ("local", "Acquisition", None),
            ("local", "AcquisitionMetadata", None),
            ("local", "AcquisitionRoundMetadata", None),
            ("local", "AnalyzeCarryOver", None),
            ("local", "CorrectCarryOver", None),
            ("local", "Normalize", None),
            ("local", "NormalizeDone", None),
            ("local", "Preprocess", None),
            ("local", "RegisterStain", None),
            ("local", "RegisterFull", None),
            ("local", "RegisterFullDone", None),
            ("local", "RegisterConvert", None),
            ("local", "RegisterViz", None),
            ("local", "RegisterVizRound", None),
            ("local", "RegisterVizDone", None),
            ("local", "SegmentViz", None),
            ("local", "StitchViz", None),
            ("local", "StitchVizRound", None),
            ("local", "StitchVizDone", None),
            ("local", "TiffStack", None),
            ("mxnet-40", "CellSegment", None),
            ("mxnet-40", "NucleusSegment", None),
            ("stitch", "StitchRound", "terastitch"),
        ],
        dtype=[("cluster_name", "O"), ("table_name", "O"), ("stitch_algorithm", "O")],
    )

    models.DaskClusterTableJoin.insert(cluster_table_join)
