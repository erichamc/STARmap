"""Method for running the pipeline effectively on a single-machine."""
import dask


def run(models, reserve_jobs=False):
    models.RawDataQaRound.populate(reserve_jobs=reserve_jobs)

    with dask.config.set(scheduler="synchronous"):
        models.TiffStackRound().populate(reserve_jobs=reserve_jobs)

    with dask.config.set(scheduler="synchronous"):
        models.PreprocessRound().populate(reserve_jobs=reserve_jobs)

    with dask.config.set(scheduler="synchronous"):
        models.StitchRound().populate(reserve_jobs=reserve_jobs)
    models.StitchDone().populate(reserve_jobs=reserve_jobs)

    models.StitchRoundConvert().populate(reserve_jobs=reserve_jobs)
    models.StitchRoundViz().populate(reserve_jobs=reserve_jobs)
    models.StitchConvertDone().populate(reserve_jobs=reserve_jobs)
    models.StitchViz().populate(reserve_jobs=reserve_jobs)

    with dask.config.set(scheduler="synchronous"):
        models.RegisterStainRound().populate(reserve_jobs=reserve_jobs)
    models.RegisterStainDone().populate(reserve_jobs=reserve_jobs)

    with dask.config.set(scheduler="synchronous"):
        models.RegisterComb().populate(reserve_jobs=reserve_jobs)

    models.RegisterFullRound().populate(reserve_jobs=reserve_jobs)

    with dask.config.set(scheduler="synchronous"):
        models.RegisterShiftRound().populate(reserve_jobs=reserve_jobs)
    models.RegisterShiftRoundConvert().populate(reserve_jobs=reserve_jobs)
    models.RegisterShiftRoundViz().populate(reserve_jobs=reserve_jobs)
    models.RegisterDone().populate(reserve_jobs=reserve_jobs)
    models.RegisterViz().populate(reserve_jobs=reserve_jobs)

    models.FeaturizeSparse().populate(reserve_jobs=reserve_jobs)

    models.NormalizeRound().populate(reserve_jobs=reserve_jobs)
    models.NormalizeRoundConvert().populate(reserve_jobs=reserve_jobs)
    models.NormalizeDone().populate(reserve_jobs=reserve_jobs)
    models.NormalizeViz().populate(reserve_jobs=reserve_jobs)

    models.Featurize().populate(reserve_jobs=reserve_jobs)
    models.GeneViz().populate(reserve_jobs=reserve_jobs)

    with dask.config.set(scheduler="synchronous"):
        models.NucleusSegment().populate(reserve_jobs=reserve_jobs)
    models.NucleusSegmentConvert().populate(reserve_jobs=reserve_jobs)

    with dask.config.set(scheduler="synchronous"):
        models.CellSegment().populate(reserve_jobs=reserve_jobs)
    models.CellSegmentConvert().populate(reserve_jobs=reserve_jobs)

    models.CellExpand().populate(reserve_jobs=reserve_jobs)
    models.CellExpandConvert().populate(reserve_jobs=reserve_jobs)
    models.SegmentViz().populate(reserve_jobs=reserve_jobs)

    models.ConvexHull().populate(reserve_jobs=reserve_jobs)

    models.FeatureSegmentJoin().populate(reserve_jobs=reserve_jobs)
    models.FeatureSparseSegmentJoin().populate(reserve_jobs=reserve_jobs)
    models.AnalyzeCarryOver().populate(reserve_jobs=reserve_jobs)

    with dask.config.set(scheduler="synchronous"):
        models.Analyze().populate(reserve_jobs=reserve_jobs)

    models.CorrectCarryOver().populate(reserve_jobs=reserve_jobs)
