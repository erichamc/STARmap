"""Tests for barcode.py module."""
import json
import pathlib

import pytest
import yaml

from starmap.storage import barcode

TESTDATA = pathlib.Path(__file__).parent / "testdata"

BASENAMES = [
    "20201211thickcombinatorialtest_ofc200_7md5_thicktest_config",
    "20201028ofc200retro4v2_ofc200_bc5_t4sm_v2_config",
]


@pytest.mark.smoke
@pytest.mark.parametrize("basename", BASENAMES)
def test_normalize_schema(basename):
    """Verify correct parsing of the scheme using schema from one dataset."""
    schema_fname = TESTDATA / (basename + ".json")
    schema_raw = json.load(schema_fname.open())
    actual_schema = barcode.normalize_schema(schema_raw)

    expected_fname = TESTDATA / (basename + "_expected.yaml")
    # yaml.dump(actual_schema, expected_fname.open("w"))
    expected_schema = yaml.load(expected_fname.open(), Loader=yaml.FullLoader)

    assert actual_schema == expected_schema
