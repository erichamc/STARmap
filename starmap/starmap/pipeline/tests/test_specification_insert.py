import pytest

from starmap.pipeline.specification_insert import insert_spec


@pytest.mark.smoke
def test_insert_spec(schema_models):
    """Verify the default pipeline specifications insert cleanly."""
    _, models = schema_models
    insert_spec(models)
    assert len(models.Specification()) > 0
