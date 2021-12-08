"""Tests for barcode.py module."""
import json

import pytest
import yaml

from starmap.storage import barcode

BASENAMES = [
    "20201211thickcombinatorialtest_ofc200_7md5_thicktest_config",
    "20201028ofc200retro4v2_ofc200_bc5_t4sm_v2_config",
    "thick_comb_20211129",
]


@pytest.mark.smoke
@pytest.mark.parametrize("basename", BASENAMES)
def test_normalize_schema(testdata, basename):
    """Verify correct parsing of dataset schema."""
    schema_fname = testdata / (basename + ".json")
    schema_raw = json.load(schema_fname.open())
    actual_schema = barcode.normalize_schema(schema_raw)

    expected_fname = testdata / (basename + "_expected.yaml")
    # yaml.dump(actual_schema, expected_fname.open("w"))
    expected_schema = yaml.load(expected_fname.open(), Loader=yaml.FullLoader)

    assert actual_schema == expected_schema
