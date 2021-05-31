import pytest

from starmap.pipeline import dask_clusters, table_metadata


@pytest.mark.smoke(reason="This is slow (7 seconds), but it is crucial it be correct.")
def test_table_list(schema_models):
    setup_tables = dask_clusters.cluster_table_join["table_name"]
    all_tables = table_metadata.get_sorted_computed_tables(*schema_models)
    assert set(setup_tables) == set(all_tables)


def test_setup_for_local(schema_models_empty):
    dask_clusters.setup_for_local(*schema_models_empty)


def test_setup_for_cloud(schema_models_empty):
    dask_clusters.setup_for_cloud(schema_models_empty[1])
