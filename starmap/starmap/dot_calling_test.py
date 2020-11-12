import pandas as pd

from starmap import dot_calling


def test_call_by_max():
    data = [
        [0, 0, 0, 0],
        [0, 0, 1, 0],
        [0, 0, 2, 0],
        [0, 0, 3, 1],
        [0, 1, 0, 0],
        [0, 1, 1, 1],
        [0, 1, 2, 0],
        [0, 1, 3, 0],
        [0, 2, 0, 0],
        [0, 2, 1, 0],
        [0, 2, 2, 1],
        [0, 2, 3, 0],
    ]
    df_signal = pd.DataFrame(data, columns=['feature', 'round', 'channel', 'signal']).set_index('feature')
    barcode_map = {'312': 'fakegene'}
    df_calls = dot_calling.call_by_max(df_signal, barcode_map)

    df_expected = pd.DataFrame([[0, '312', 'fakegene']], columns=['feature', 'barcode', 'gene']).set_index('feature')
    pd.testing.assert_frame_equal(df_calls, df_expected)


def test_call_by_pct():
    data = [
        [3, 0, 0, 0],
        [3, 0, 1, 0],
        [3, 0, 2, 0],
        [3, 0, 3, 1],
        [3, 1, 0, 0],
        [3, 1, 1, 1],
        [3, 1, 2, 0],
        [3, 1, 3, 0],
        [3, 2, 0, 0],
        [3, 2, 1, 0],
        [3, 2, 2, 1],
        [3, 2, 3, 0],
        [9, 0, 0, 0],
        [9, 0, 1, 1],
        [9, 0, 2, 0],
        [9, 0, 3, 0],
        [9, 1, 0, 1],
        [9, 1, 1, 0],
        [9, 1, 2, 0],
        [9, 1, 3, 0],
        [9, 2, 0, 0],
        [9, 2, 1, 0],
        [9, 2, 2, 0],
        [9, 2, 3, 1],
    ]
    df_signal = pd.DataFrame(data, columns=['feature', 'round', 'channel', 'signal']).set_index('feature')
    barcode_map = {'312': 'geneA', '103': 'geneB'}
    df_calls = dot_calling.call_by_max(df_signal, barcode_map)

    data_expected = [
        [9, '103', 'geneB'],
        [3, '312', 'geneA'],
    ]
    df_expected = pd.DataFrame(data_expected, columns=['feature', 'barcode', 'gene']).set_index('feature')
    pd.testing.assert_frame_equal(df_calls, df_expected, check_like=True)
