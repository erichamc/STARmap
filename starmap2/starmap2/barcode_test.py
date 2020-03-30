"""Tests for barcode.py module."""
import json
import os

from . import barcode

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


def test_20200214ofcthinretro():
    """Verify correct barcode-to-gene map using schema from 20200214ofcthinretro dataset."""
    schema_fname = os.path.join(TESTDATA, '20200214ofcthinretro_schema.json')
    schema = json.load(open(schema_fname))
    actual_dict = barcode.barcode_to_gene_dict_from_schema(schema)

    expected_fname = os.path.join(TESTDATA, '20200214ofcthinretro_map.json')
    expected_dict = json.load(open(expected_fname))

    assert actual_dict == expected_dict
