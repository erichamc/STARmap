import datajoint as dj


class TableInfoError(Exception):
    pass


def sorted_table_info(schema, models):
    # The use of datajoint in this project is hacky, so the normal ways to
    # extract a sorted table list do not work.  The list is hard-coded here, and
    # verified to match existing tables.  This list will need to be updated
    # Computed tables are added/removed from the pipeline.
    # Note that this is topologically sorted, and python dictionaries respect
    # ordering.
    info = {
        "Acquisition": {},
        "AcquisitionMetadata": {},
        "AcquisitionRoundMetadata": {},
        "TiffStack": {},
        "TiffStackRound": {},
        "RawDataQaRound": {},
        "Preprocess": {},
        "PreprocessRound": {"gpu": True},
        "Stitch": {},
        "StitchRound": {"gpu": True},
        "StitchConvert": {},
        "StitchConvertRound": {},
        "StitchViz": {},
        "StitchVizRound": {},
        "StitchVizDone": {},
        "RegisterStain": {},
        "RegisterStainRound": {"gpu": True},
        "RegisterComb": {"gpu": True},
        "RegisterFull": {},
        "RegisterFullRound": {"gpu": True},
        "RegisterFullDone": {},
        "RegisterConvert": {},
        "RegisterConvertRound": {},
        "RegisterViz": {},
        "RegisterVizRound": {},
        "RegisterVizDone": {},
        "FeaturizeSparse": {},
        "Normalize": {},
        "NormalizeRound": {},
        "NormalizeDone": {},
        "Featurize": {},
        "NucleusSegment": {"gpu": True},
        "NucleusSegmentConvert": {},
        "CellSegment": {"gpu": True},
        "CellSegmentConvert": {},
        "CellExpand": {"gpu": True},
        "CellExpandConvert": {},
        "SegmentViz": {},
        "ConvexHull": {},
        "FeatureSegmentJoin": {},
        "FeatureSparseSegmentJoin": {},
        "AnalyzeCarryOver": {},
        "Analyze": {"gpu": True},
        "CorrectCarryOver": {},
    }
    expected_set = set(info)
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
        raise TableInfoError(
            "table_info is out of sync.\n  Missing from schema: %s\n  Missing from list: %s"
            % (missing_from_schema, missing_from_list)
        )

    return info
