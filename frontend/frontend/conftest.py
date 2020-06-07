"""Common setup for frontend tests."""

import pytest


@pytest.fixture(name='client', scope='function')
def fixture_client():
    """Setup webserver.  Teardown test db on exit."""
    import main
    main.app.config['WTF_CSRF_ENABLED'] = False
    with main.app.test_client() as client:
        yield client

    # Need to figure out how to create test schema and then drop it
    # schema.drop(force=True)
