"""Configuration of the different types of dask clusters to be managed."""

import numpy as np

from starmap import pipeline

MODELS = pipeline.get_models()

# Data taken 2020/04/10 via `models.DaskCluster.fetch()`
CLUSTER = np.array(
    [
        ("cpu-2-20", 2, 2, 20, 0, None, 10, 80, 1),
        ("cpu-8-180", 8, 8, 180, 0, None, 3, 15, 1),
        ("gpu-10", 1, 1, 10, 1, None, 20, 100, 1),
        ("gpu-20", 1, 3, 20, 1, None, 20, 100, 1),
        ("gpu-40", 1, 7, 45, 1, None, 20, 100, 1),
        ("local", 0, 0, 0, 0, None, 0, 0, 1),
        ("mxnet-40", 1, 7, 45, 1, None, 10, 200, 1),
        ("stitch", 1, 15, 90, 1, "stitcher", 0, 20, 1),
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
        ("run", "<i8"),
    ],
)
MODELS.DaskCluster.insert(CLUSTER)

# Data taken 2020/04/10 via `models.DaskClusterTableJoin.fetch()`
CLUSTER_TABLE_JOIN = np.array(
    [
        ("cpu-8-180", "Analyze", None),
        ("cpu-8-180", "ConvexHull", None),
        ("cpu-8-180", "FeatureSegmentJoin", None),
        ("cpu-8-180", "FeatureSparseSegmentJoin", None),
        ("cpu-8-180", "Featurize", None),
        ("cpu-8-180", "FeaturizeSparse", None),
        ("cpu-8-180", "GeneViz", None),
        ("cpu-8-180", "NormalizeRound", None),
        ("cpu-8-180", "RawDataQaRound", None),
        ("cpu-8-180", "StitchRound", "adjacent"),
        ("cpu-8-180", "StitchRoundConvert", None),
        ("gpu-20", "CellExpand", None),
        ("gpu-20", "RegisterComb", None),
        ("gpu-20", "RegisterShiftRound", None),
        ("gpu-20", "RegisterStainRound", None),
        ("gpu-40", "PreprocessRound", None),
        ("gpu-40", "TiffStackRound", None),
        ("local", "Acquisition", None),
        ("local", "AcquisitionRoundMetadata", None),
        ("local", "AnalyzeCarryOver", None),
        ("local", "CorrectCarryOver", None),
        ("local", "NormalizeDone", None),
        ("local", "NormalizeViz", None),
        ("local", "RegisterDone", None),
        ("local", "RegisterFullRound", None),
        ("local", "RegisterShiftRoundViz", None),
        ("local", "RegisterStainDone", None),
        ("local", "RegisterViz", None),
        ("local", "SegmentViz", None),
        ("local", "StitchConvertDone", None),
        ("local", "StitchDone", None),
        ("local", "StitchRoundViz", None),
        ("local", "StitchViz", None),
        ("mxnet-40", "CellSegment", None),
        ("mxnet-40", "NucleusSegment", None),
        ("stitch", "StitchRound", "terastitch"),
    ],
    dtype=[("cluster_name", "O"), ("table_name", "O"), ("stitch_algorithm", "O")],
)

MODELS.DaskClusterTableJoin.insert(CLUSTER_TABLE_JOIN)
