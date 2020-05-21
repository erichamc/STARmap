"""Tests for thick_models.py"""
import pytest
from sqlalchemy_utils import create_database
from sqlalchemy_utils import database_exists
from sqlalchemy_utils import drop_database

from starmap2 import thick_models


@pytest.mark.db
def test_db_creation(db_engine):
    """Test that the db schema can be created."""
    assert not database_exists(db_engine.url), 'Test database already exists.'
    try:
        create_database(db_engine.url)
        thick_models.Metadata.create_all(db_engine)
    finally:
        drop_database(db_engine.url)
