"""Method for running the pipeline effectively on a single-machine."""
import dask


def run(models):
    models.TiffStack().populate(reserve_jobs=True)
    models.TiffStackRound().populate(reserve_jobs=True)

    models.Preprocess().populate(reserve_jobs=True)
    # Do each task sequentially, so the GPU does not get overwhelmed.
    with dask.config.set(scheduler='synchronous'):
        models.PreprocessRound().populate(reserve_jobs=True)

    models.Stitch().populate(reserve_jobs=True)
    models.StitchRound().populate(reserve_jobs=True)
    models.StitchDone().populate(reserve_jobs=True)

    models.StitchRoundViz().populate(reserve_jobs=True)
    models.StitchViz().populate(reserve_jobs=True)

    models.RegisterCalcStain().populate(reserve_jobs=True)
    # Do each task sequentially, so the GPU does not get overwhelmed.
    with dask.config.set(scheduler='synchronous'):
        models.RegisterCalcStainRound().populate(reserve_jobs=True)
        models.RegisterCalcComb().populate(reserve_jobs=True)

    models.RegisterFull().populate(reserve_jobs=True)
    models.RegisterFullRound().populate(reserve_jobs=True)

    models.RegisterShift().populate(reserve_jobs=True)
    models.RegisterShiftRound().populate(reserve_jobs=True)
    models.RegisterDone().populate(reserve_jobs=True)
    models.RegisterViz().populate(reserve_jobs=True)

    models.Normalize().populate(reserve_jobs=True)
    # Do each task sequentially, so the GPU does not get overwhelmed.
    with dask.config.set(scheduler='synchronous'):
        models.NormalizeRound().populate(reserve_jobs=True)
    models.NormalizeDone().populate(reserve_jobs=True)

    models.Featurize().populate(reserve_jobs=True)
    models.DotCalling().populate(reserve_jobs=True)
