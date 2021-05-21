import pytest

from starmap.pipeline import dask_clusters


@pytest.mark.smoke
def test_create_metadata(models):
    """Test to verify that metadata is created."""
    # The metadata changes often, so no need to check the contents of the metadata.
    dask_clusters.setup_metadata(models)
    assert len(models.DaskCluster()) > 0
    assert len(models.DaskClusterTableJoin()) > 0
