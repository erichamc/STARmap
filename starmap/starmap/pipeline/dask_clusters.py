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
        "num_workers": 0,
    }
    models.DaskCluster.insert1(local_cluster)

    computed_tables = pipeline.get_sorted_computed_tables(schema, models)
    joins = [
        {"cluster_kind": "local", "num_workers": 0, "table_name": t}
        for t in computed_tables
    ]
    models.DaskClusterTableJoin.insert(joins)


def setup_for_cloud(models):
    cluster = np.array(
        [
            ("cpu-1-6", 1, 1, 7, 0, None, 0, 100),
            ("cpu-1-24", 1, 1, 21, 0, None, 0, 50),
            ("gpu-20", 1, 3, 21, 1, None, 0, 60),
            ("gpu-40", 1, 7, 45, 1, None, 0, 60),
            ("local", 0, 0, 0, 0, None, 0, 0),
            ("mxnet-40", 1, 7, 45, 1, None, 1, 50),
            ("stitch", 1, 15, 90, 1, "stitcher", 0, 1),
        ],
        dtype=[
            ("cluster_kind", "O"),
            ("worker_cores", "<i8"),
            ("reserved_cores", "<i8"),
            ("worker_memory", "<i8"),
            ("num_gpus", "<i8"),
            ("affinity_label", "O"),
            ("skip_decide_worker", "<i8"),
            ("num_workers", "<i8"),
        ],
    )
    models.DaskCluster.insert(cluster)
    models.DaskClusterTableJoin.insert(cluster_table_join)


cluster_table_join = np.array(
    [
        ("cpu-1-6", 30, "CellExpandConvert", None),
        ("cpu-1-6", 30, "CellSegmentConvert", None),
        ("cpu-1-6", 30, "ConvexHull", None),
        ("cpu-1-6", 30, "FeatureSegmentJoin", None),
        ("cpu-1-6", 30, "FeatureSparseSegmentJoin", None),
        ("cpu-1-6", 30, "Featurize", None),
        ("cpu-1-6", 30, "NormalizeRound", None),
        ("cpu-1-6", 30, "NucleusSegmentConvert", None),
        ("cpu-1-6", 30, "RawDataQaRound", None),
        ("cpu-1-6", 30, "RegisterConvertRound", None),
        ("cpu-1-6", 30, "StitchRound", "adjacent"),
        ("cpu-1-6", 30, "StitchConvertRound", None),
        ("cpu-1-6", 30, "TiffStackRound", None),
        ("cpu-1-24", 50, "Analyze", None),
        ("cpu-1-24", 50, "FeaturizeSparse", None),
        ("gpu-20", 10, "CellExpand", None),
        ("gpu-20", 10, "RegisterFullRound", None),
        ("gpu-20", 10, "RegisterComb", None),
        ("gpu-20", 10, "RegisterStainRound", None),
        ("gpu-40", 10, "PreprocessRound", None),
        ("local", 0, "Acquisition", None),
        ("local", 0, "AcquisitionMetadata", None),
        ("local", 0, "AcquisitionRoundMetadata", None),
        ("local", 0, "AnalyzeCarryOver", None),
        ("local", 0, "CorrectCarryOver", None),
        ("local", 0, "Normalize", None),
        ("local", 0, "NormalizeDone", None),
        ("local", 0, "Preprocess", None),
        ("local", 0, "RegisterStain", None),
        ("local", 0, "RegisterFull", None),
        ("local", 0, "RegisterFullDone", None),
        ("local", 0, "RegisterConvert", None),
        ("local", 0, "RegisterViz", None),
        ("local", 0, "RegisterVizRound", None),
        ("local", 0, "RegisterVizDone", None),
        ("local", 0, "SegmentViz", None),
        ("local", 0, "Stitch", None),
        ("local", 0, "StitchDone", None),
        ("local", 0, "StitchConvert", None),
        ("local", 0, "StitchViz", None),
        ("local", 0, "StitchVizRound", None),
        ("local", 0, "StitchVizDone", None),
        ("local", 0, "TiffStack", None),
        ("mxnet-40", 100, "CellSegment", None),
        ("mxnet-40", 100, "NucleusSegment", None),
        ("stitch", 1, "StitchRound", "terastitch"),
    ],
    dtype=[
        ("cluster_kind", "O"),
        ("num_workers", "<i8"),
        ("table_name", "O"),
        ("stitch_algorithm", "O"),
    ],
)
