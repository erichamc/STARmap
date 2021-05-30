import pytest

from starmap.pipeline import dask_clusters, table_metadata


@pytest.mark.smoke(reason="This is slow (7 seconds), but it is crucial it be correct.")
def test_setup_for_local(schema_models):
    setup_tables = dask_clusters.cluster_table_join["table_name"]
    all_tables = table_metadata.get_sorted_computed_tables(*schema_models)
    assert set(setup_tables) == set(all_tables)
