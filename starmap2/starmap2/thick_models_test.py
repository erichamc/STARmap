"""Tests for the thick_models.py module."""
import uuid
import pytest
from starmap2 import thick_models


@pytest.mark.db
def test_schema_valid():
    """Verify the schema can be created."""
    prefix = 'dev_' + uuid.uuid4().hex[:16]
    # The following will raise an error if the database models are invalid.
    thick_models.get_schema(prefix, '/proc_dir', '/viz_dir')
