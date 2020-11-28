"""Method for running the pipeline effectively on a single-machine."""
import dask


def run(models, reserve_jobs=False):
    models.AcquisitionRoundInitQa.populate(reserve_jobs=reserve_jobs)

    models.TiffStack().populate(reserve_jobs=reserve_jobs)
    with dask.config.set(scheduler='synchronous'):
        models.TiffStackRound().populate(reserve_jobs=reserve_jobs)

    models.Preprocess().populate(reserve_jobs=reserve_jobs)
    with dask.config.set(scheduler='synchronous'):
        models.PreprocessRound().populate(reserve_jobs=reserve_jobs)

    models.Stitch().populate(reserve_jobs=reserve_jobs)
    with dask.config.set(scheduler='synchronous'):
        models.StitchRound().populate(reserve_jobs=reserve_jobs)
    models.StitchDone().populate(reserve_jobs=reserve_jobs)

    models.StitchRoundConvert().populate(reserve_jobs=reserve_jobs)
    models.StitchRoundViz().populate(reserve_jobs=reserve_jobs)
    models.StitchViz().populate(reserve_jobs=reserve_jobs)

    models.RegisterCalcStain().populate(reserve_jobs=reserve_jobs)
    with dask.config.set(scheduler='synchronous'):
        models.RegisterCalcStainRound().populate(reserve_jobs=reserve_jobs)
        models.RegisterCalcComb().populate(reserve_jobs=reserve_jobs)

    models.RegisterFull().populate(reserve_jobs=reserve_jobs)
    models.RegisterFullRound().populate(reserve_jobs=reserve_jobs)

    models.RegisterShift().populate(reserve_jobs=reserve_jobs)
    with dask.config.set(scheduler='synchronous'):
        models.RegisterShiftRound().populate(reserve_jobs=reserve_jobs)
    models.RegisterShiftRoundViz().populate(reserve_jobs=reserve_jobs)
    models.RegisterDone().populate(reserve_jobs=reserve_jobs)
    models.RegisterViz().populate(reserve_jobs=reserve_jobs)

    models.Normalize().populate(reserve_jobs=reserve_jobs)
    models.NormalizeRound().populate(reserve_jobs=reserve_jobs)
    models.NormalizeDone().populate(reserve_jobs=reserve_jobs)
    models.NormalizeViz().populate(reserve_jobs=reserve_jobs)

    models.Featurize().populate(reserve_jobs=reserve_jobs)
    models.GeneViz().populate(reserve_jobs=reserve_jobs)

    with dask.config.set(scheduler='synchronous'):
        models.NucleusSegment().populate(reserve_jobs=reserve_jobs)
        models.CellSegment().populate(reserve_jobs=reserve_jobs)
    models.CellExpand().populate(reserve_jobs=reserve_jobs)
    models.SegmentViz().populate(reserve_jobs=reserve_jobs)

    models.ConvexHull().populate(reserve_jobs=reserve_jobs)
    models.FeatureSegmentJoin().populate(reserve_jobs=reserve_jobs)

    with dask.config.set(scheduler='synchronous'):
        models.Analyze().populate(reserve_jobs=reserve_jobs)
