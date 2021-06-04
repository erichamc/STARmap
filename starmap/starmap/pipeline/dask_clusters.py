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
    joins = [{"cluster_kind": "local", "table_name": t} for t in computed_tables]
    models.DaskClusterTableJoin.insert(joins)


def setup_for_cloud(models):
    cluster = np.array(
        [
            ("cpu-1-6", 1, 1, 7, 0, None, 0, 10, 100, 1),
            ("cpu-1-24", 1, 1, 21, 0, None, 0, 5, 50, 1),
            ("gpu-20", 1, 3, 21, 1, None, 0, 5, 60, 1),
            ("gpu-40", 1, 7, 45, 1, None, 0, 5, 60, 1),
            ("local", 0, 0, 0, 0, None, 0, 0, 0, 0),
            ("mxnet-40", 1, 7, 45, 1, None, 1, 5, 50, 0),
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
        ("cpu-1-6", "CellExpandConvert", None),
        ("cpu-1-6", "CellSegmentConvert", None),
        ("cpu-1-6", "ConvexHull", None),
        ("cpu-1-6", "FeatureSegmentJoin", None),
        ("cpu-1-6", "FeatureSparseSegmentJoin", None),
        ("cpu-1-6", "Featurize", None),
        ("cpu-1-6", "NormalizeRound", None),
        ("cpu-1-6", "NucleusSegmentConvert", None),
        ("cpu-1-6", "RawDataQaRound", None),
        ("cpu-1-6", "RegisterConvertRound", None),
        ("cpu-1-6", "StitchRound", "adjacent"),
        ("cpu-1-6", "TiffStackRound", None),
        ("cpu-1-24", "Analyze", None),
        ("cpu-1-24", "FeaturizeSparse", None),
        ("cpu-1-24", "StitchConvertRound", None),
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
        ("local", "Stitch", None),
        ("local", "StitchDone", None),
        ("local", "StitchConvert", None),
        ("local", "StitchViz", None),
        ("local", "StitchVizRound", None),
        ("local", "StitchVizDone", None),
        ("local", "TiffStack", None),
        ("mxnet-40", "CellSegment", None),
        ("mxnet-40", "NucleusSegment", None),
        ("stitch", "StitchRound", "terastitch"),
    ],
    dtype=[
        ("cluster_kind", "O"),
        ("table_name", "O"),
        ("stitch_algorithm", "O"),
    ],
)
