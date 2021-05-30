import pytest

from starmap.pipeline import table_metadata


@pytest.mark.smoke
def test_sorted_table_info(schema_models):
    """Test to verify that metadata is created."""
    # The metadata changes often, so no need to check the contents of the metadata.
    info = table_metadata.get_sorted_computed_tables(*schema_models)
    assert len(info) > 0
