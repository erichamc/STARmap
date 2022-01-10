import pytest

from main import get_acquisition_name, get_round_details

ACQ_TESTDATA = [
    ("gs://foobar/somefile/20200106OFC8s3_OFC36retro4_config.done", "20200106OFC8s3")
]

RND_TESTDATA = [
    (
        "gs://starmap-prod/data/raw/ycyackle/ycyackle_210530_round6_2021-06-01_00.15.18.done",
        ("ycyackle_210530", 6, "ycyackle_210530_round6_2021-06-01_00.15.18"),
    ),
    (
        "gs://starmap-prod/data/raw/thick_comb_20211129/experimental/round0_20211129_163514.done",
        ("thick_comb_20211129", 0, "round0_20211129_163514"),
    ),
]


@pytest.mark.parametrize("filename,expected_name", ACQ_TESTDATA)
def test_get_acquisition_name(filename, expected_name):
    assert get_acquisition_name(filename) == expected_name


@pytest.mark.parametrize("filename,expected", RND_TESTDATA)
def test_get_round_details(filename, expected):
    assert get_round_details(filename) == expected
