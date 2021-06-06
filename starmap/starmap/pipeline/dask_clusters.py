"""Configuration of the different types of dask clusters to be managed."""

import numpy as np

from starmap import pipeline


def setup_for_local(schema, models):
    local_cluster = {
        "cluster_kind": "local",
        "worker_cores": 0,
        "reserved_cores": 0,
        "worker_memory": 0,
        "num_gpus": 0,
        "affinity_label": None,
        "skip_decide_worker": 0,
        "min_workers": 0,
        "num_workers": 0,
        "adapt": 0,
    }
    models.DaskCluster.insert1(local_cluster)

    computed_tables = pipeline.get_sorted_computed_tables(schema, models)
    # Local clusters use max_calls=0 (which will be None) for all tables.
    joins = [
        {"cluster_kind": "local", "table_name": t, "max_calls": 0}
        for t in computed_tables
    ]
    models.DaskClusterTableJoin.insert(joins)


def setup_for_cloud(models):
    cluster = np.array(
        [
            ("cpu-1-6", 1, 1, 7, 0, None, 0, 10, 200, 1),
            ("cpu-1-24", 1, 1, 21, 0, None, 0, 10, 200, 1),
            ("cpu-1-45", 1, 1, 45, 0, None, 0, 10, 200, 1),
            ("gpu-20", 1, 3, 21, 1, None, 0, 5, 100, 1),
            ("gpu-40", 1, 7, 45, 1, None, 0, 5, 100, 1),
            ("local", 0, 0, 0, 0, None, 0, 0, 0, 0),
            ("mxnet-40", 1, 7, 45, 1, None, 1, 5, 100, 1),
            ("stitch", 1, 15, 90, 1, "stitcher", 0, 1, 1, 0),
        ],
        dtype=[
            ("cluster_kind", "O"),
            ("worker_cores", "<i8"),
            ("reserved_cores", "<i8"),
            ("worker_memory", "<i8"),
            ("num_gpus", "<i8"),
            ("affinity_label", "O"),
            ("skip_decide_worker", "<i8"),
            ("min_workers", "<i8"),
            ("num_workers", "<i8"),
            ("adapt", "<i8"),
        ],
    )
    models.DaskCluster.insert(cluster)
    models.DaskClusterTableJoin.insert(cluster_table_join)


cluster_table_join = np.array(
    [
        ("cpu-1-6", "CellExpandConvert", None, 1),
        ("cpu-1-6", "CellSegmentConvert", None, 1),
        ("cpu-1-6", "ConvexHull", None, 1),
        ("cpu-1-6", "FeatureSegmentJoin", None, 1),
        ("cpu-1-6", "FeatureSparseSegmentJoin", None, 1),
        ("cpu-1-6", "Featurize", None, 1),
        ("cpu-1-6", "NormalizeRound", None, 1),
        ("cpu-1-6", "NucleusSegmentConvert", None, 1),
        ("cpu-1-6", "RawDataQaRound", None, 1),
        ("cpu-1-6", "RegisterConvertRound", None, 1),
        ("cpu-1-45", "StitchRound", "adjacent", 1),
        ("cpu-1-6", "StitchConvertRound", None, 1),
        ("cpu-1-6", "TiffStackRound", None, 1),
        ("cpu-1-24", "Analyze", None, 1),
        ("cpu-1-24", "FeaturizeSparse", None, 1),
        ("gpu-20", "CellExpand", None, 1),
        ("gpu-20", "RegisterFullRound", None, 1),
        ("gpu-20", "RegisterComb", None, 1),
        ("gpu-20", "RegisterStainRound", None, 1),
        ("gpu-40", "PreprocessRound", None, 1),
        ("mxnet-40", "CellSegment", None, 1),
        ("mxnet-40", "NucleusSegment", None, 1),
        ("stitch", "StitchRound", "terastitch", 1),
        ("local", "AnalyzeCarryOver", None, 1),
        ("local", "CorrectCarryOver", None, 1),
        ("local", "Acquisition", None, 0),
        ("local", "AcquisitionMetadata", None, 0),
        ("local", "AcquisitionRoundMetadata", None, 0),
        ("local", "Normalize", None, 0),
        ("local", "NormalizeDone", None, 0),
        ("local", "Preprocess", None, 0),
        ("local", "RegisterStain", None, 0),
        ("local", "RegisterFull", None, 0),
        ("local", "RegisterFullDone", None, 0),
        ("local", "RegisterConvert", None, 0),
        ("local", "RegisterViz", None, 0),
        ("local", "RegisterVizRound", None, 0),
        ("local", "RegisterVizDone", None, 0),
        ("local", "SegmentViz", None, 0),
        ("local", "Stitch", None, 0),
        ("local", "StitchDone", None, 0),
        ("local", "StitchConvert", None, 0),
        ("local", "StitchViz", None, 0),
        ("local", "StitchVizRound", None, 0),
        ("local", "StitchVizDone", None, 0),
        ("local", "TiffStack", None, 0),
    ],
    dtype=[
        ("cluster_kind", "O"),
        ("table_name", "O"),
        ("stitch_algorithm", "O"),
        ("max_calls", "<i8"),
    ],
)
