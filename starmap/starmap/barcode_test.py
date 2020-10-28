"""Tests for barcode.py module."""
import json
import pathlib
import pytest

from starmap import barcode

TESTDATA = pathlib.Path(__file__).parent / 'testdata'


@pytest.mark.smoke
def test_ofc200_bc5_t4sm_v2_schema():
    """Verify correct parsing of the scheme using schema from ofc200_bc5_t4sm_v2 dataset."""
    prefix = 'ofc200_bc5_t4sm_v2_config'
    schema_fname = TESTDATA / (prefix + '.json')
    schema_raw = json.load(schema_fname.open())
    actual_schema = barcode.normalize_schema(schema_raw)

    expected_fname = TESTDATA / (prefix + '_expected.json')
    expected_schema = json.load(expected_fname.open())

    assert actual_schema == expected_schema
