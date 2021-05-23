"""Common setup for frontend tests."""
import os

import datajoint as dj
import pytest


@pytest.fixture
def client():
    """Setup webserver.  Teardown test db on exit."""
    import app.main

    app.main.app.config["WTF_CSRF_ENABLED"] = False
    with app.main.app.test_client() as tclient:
        yield tclient


@pytest.fixture(autouse=True)
def models():
    schema = os.environ["STARMAP_DB_PREFIX"]
    db_name = f"{schema}_starmap"
    models = dj.create_virtual_module("pipeline_test_models.py", db_name)
    delete_all_tables(models)
    yield models
    delete_all_tables(models)


def delete_all_tables(models):
    dj.config["safemode"] = False
    with models.schema.connection.transaction:
        for attr in models.__dict__.keys():
            if not attr.startswith("__") and attr != "schema":
                table = getattr(models, attr)
                table.delete()
    dj.config["safemode"] = True
