"""Tests for worker.py"""
import multiprocessing
import pytest
import uuid

import datajoint as dj
import numpy as np

from starmap import worker

schema = dj.schema('dev_worker_test_' + uuid.uuid4().hex[:16])


@schema
class Manual(dj.Manual):
    definition = """
    mkey: int
    ---
    mvalue: int
    """


@schema
class Computed(dj.Computed):
    definition = """
    -> Manual
    ---
    cvalue: int
    """

    def make(self, key):
        mvalue = (Manual & key).fetch1('mvalue')
        key['cvalue'] = 2 * mvalue
        self.insert1(key)


@schema
class Computed2(dj.Computed):
    definition = """
    -> Manual
    ---
    cvalue: int
    """

    def make(self, key):
        mvalue = (Manual & key).fetch1('mvalue')
        key['cvalue'] = 3 * mvalue
        self.insert1(key)


@pytest.fixture(autouse=True)
def clean_db():
    yield
    Computed().delete_quick()
    Computed2().delete_quick()
    Manual().delete_quick()


def test_one_key():
    Manual.insert1({'mkey': 1, 'mvalue': 2})
    pool = multiprocessing.Pool(1)
    worker.populate_tables_loop(pool, [Computed])
    pool.close()
    pool.join()

    actual = Computed.fetch(order_by='mkey')
    expected = np.array([(1, 4)], dtype=[('mkey', '<i8'), ('cvalue', '<i8')])
    np.testing.assert_array_equal(actual, expected)


def test_multiple_keys():
    Manual.insert1({'mkey': 1, 'mvalue': 2})
    Manual.insert1({'mkey': 2, 'mvalue': 4})
    pool = multiprocessing.Pool(2)
    worker.populate_tables_loop(pool, [Computed])
    pool.close()
    pool.join()

    actual = Computed.fetch(order_by='mkey')
    expected = np.array([(1, 4), (2, 8)], dtype=[('mkey', '<i8'), ('cvalue', '<i8')])
    np.testing.assert_array_equal(actual, expected)


def test_multiple_tables():
    Manual.insert1({'mkey': 1, 'mvalue': 2})
    pool = multiprocessing.Pool(2)
    worker.populate_tables_loop(pool, [Computed, Computed2])
    pool.close()
    pool.join()

    actual = Computed.fetch()
    expected = np.array([(1, 4)], dtype=[('mkey', '<i8'), ('cvalue', '<i8')])
    np.testing.assert_array_equal(actual, expected)

    actual = Computed2.fetch()
    expected = np.array([(1, 6)], dtype=[('mkey', '<i8'), ('cvalue', '<i8')])
    np.testing.assert_array_equal(actual, expected)


def test_multiple_keys_and_tables():
    Manual.insert1({'mkey': 1, 'mvalue': 2})
    Manual.insert1({'mkey': 2, 'mvalue': 4})
    pool = multiprocessing.Pool(2)
    worker.populate_tables_loop(pool, [Computed, Computed2])
    pool.close()
    pool.join()

    actual = Computed.fetch(order_by=['mkey'])
    expected = np.array([(1, 4), (2, 8)], dtype=[('mkey', '<i8'), ('cvalue', '<i8')])
    np.testing.assert_array_equal(actual, expected)

    actual = Computed2.fetch(order_by=['mkey'])
    expected = np.array([(1, 6), (2, 12)], dtype=[('mkey', '<i8'), ('cvalue', '<i8')])
    np.testing.assert_array_equal(actual, expected)
