"""Common setup for frontend tests."""

import os

import pytest


@pytest.fixture(name='client', scope='function')
def fixture_client():
    """Setup webserver.  Teardown test db on exit."""
    assert os.environ['DJ_DB_PREFIX'] == 'test', 'Environment is not setup for testing'
    import main
    main.app.config['WTF_CSRF_ENABLED'] = False
    with main.app.test_client() as client:
        yield client
    from starmap.datajoint import pipeline_thick
    pipeline_thick.SCHEMA.drop(force=True)
