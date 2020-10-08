"""Tests for barcode.py module."""
import json
import os
import pytest

from starmap import barcode

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.mark.smoke
def test_20200214ofcthinretro_schema():
    """Verify correct parsing of the scheme using schema from 20200214ofcthinretro dataset."""
    schema_fname = os.path.join(TESTDATA, '20200214ofcthinretro_schema.json')
    schema_raw = json.load(open(schema_fname))
    actual_schema = barcode.normalize_schema(schema_raw)

    expected_fname = os.path.join(TESTDATA, '20200214ofcthinretro_schema_expected.json')
    expected_schema = json.load(open(expected_fname))

    assert actual_schema == expected_schema


@pytest.mark.smoke
def test_20200106OFC10s3_schema():
    """Verify correct parsing of the scheme using schema from 20200106OFC10s3 dataset."""
    schema_fname = os.path.join(TESTDATA, '20200106OFC10s3_OFC36retro4_config.json')
    schema_raw = json.load(open(schema_fname))
    actual_schema = barcode.normalize_schema(schema_raw)

    expected_fname = os.path.join(TESTDATA, '20200106OFC10s3_OFC36retro4_schema_expected.json')
    expected_schema = json.load(open(expected_fname))

    assert actual_schema == expected_schema
