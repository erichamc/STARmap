"""Common setup for frontend tests."""
import pytest


@pytest.fixture
def client():
    """Setup webserver.  Teardown test db on exit."""
    import app.main
    app.main.app.config['WTF_CSRF_ENABLED'] = False
    with app.main.app.test_client() as tclient:
        yield tclient

    # Need to figure out how to create test schema and then drop it
    # schema.drop(force=True)
