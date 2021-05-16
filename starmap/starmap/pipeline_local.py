"""Method for running the pipeline effectively on a single-machine."""
import dask
import datajoint as dj


class PipelineError(Exception):
    pass


def get_table_info(schema, models):
    # The use of datajoint in this project is hacky, so the normal ways to
    # extract a sorted table list do not work.  The list is hard-coded here, and
    # verified to match existing tables.  This list will need to be updated
    # Computed tables are added/removed from the pipeline.
    # Note that this is topologically sorted, and python dictionaries respect
    # ordering.
    table_info = {
        "Acquisition": {},
        "AcquisitionRoundMetadata": {},
        "TiffStackRound": {},
        "RawDataQaRound": {},
        "PreprocessRound": {"gpu": True},
        "StitchRound": {"gpu": True},
        "StitchRoundConvert": {},
        "StitchRoundViz": {},
        "StitchConvertDone": {},
        "StitchViz": {},
        "RegisterStainRound": {"gpu": True},
        "RegisterStainDone": {},
        "RegisterComb": {"gpu": True},
        "RegisterFullRound": {"gpu": True},
        "RegisterFullRoundConvert": {},
        "RegisterFullRoundViz": {},
        "RegisterDone": {},
        "RegisterViz": {},
        "FeaturizeSparse": {},
        "NormalizeRound": {},
        "NormalizeRoundConvert": {},
        "NormalizeDone": {},
        "NormalizeViz": {},
        "Featurize": {},
        "NucleusSegment": {"gpu": True},
        "NucleusSegmentConvert": {},
        "CellSegment": {"gpu": True},
        "CellSegmentConvert": {},
        "CellExpand": {},
        "CellExpandConvert": {},
        "SegmentViz": {},
        "ConvexHull": {},
        "FeatureSegmentJoin": {},
        "FeatureSparseSegmentJoin": {},
        "AnalyzeCarryOver": {},
        "Analyze": {"gpu": True},
        "CorrectCarryOver": {},
    }
    expected_set = set(table_info)
    existing_set = set(
        [
            dj.table.lookup_class_name(table, context=models.__dict__)
            for table in dj.Diagram(schema).topological_sort()
            if dj.diagram._get_tier(table) == dj.Computed
        ]
    )
    if expected_set != existing_set:
        missing_from_schema = expected_set - existing_set
        missing_from_list = existing_set - expected_set
        raise PipelineError(
            "table_info is out of sync.\nMissing from schema:%s\nMissing from list:%s."
            % (missing_from_schema, missing_from_list)
        )

    return table_info


def run(models, table_info, reserve_jobs=False):
    for class_name, info in table_info.items():
        table = models.__dict__[class_name]
        if info.get("gpu"):
            with dask.config.set(scheduler="synchronous"):
                table().populate(reserve_jobs=reserve_jobs)
        else:
            table().populate(reserve_jobs=reserve_jobs)
