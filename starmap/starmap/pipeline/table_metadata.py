import datajoint as dj


# NOTE: The topological sort order here is not guaranteed to fully complete an
# acquisition in less than 3 passes.
# TODO: Create a better ordering that will complete an acquisition in
# a single pass.
def get_sorted_computed_tables(schema, models):
    return [
        dj.table.lookup_class_name(table, context=models.__dict__)
        for table in dj.Diagram(schema).topological_sort()
        if dj.diagram._get_tier(table) == dj.Computed
    ]
