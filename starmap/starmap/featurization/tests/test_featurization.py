import dask
import pytest
from dask.dataframe.utils import assert_eq

from starmap import featurization


@pytest.mark.smoke
def test_sequential(seq_testdata):
    ddf_coords, ddf_signal = featurization.featurize(
        seq_testdata.image,
        diameter=(9, 9, 9),
        minmass=1000,
        separation=(9, 9, 9),
        crop=(3, 3, 3),
    )
    assert_eq(ddf_coords, seq_testdata.df_coords)
    assert_eq(ddf_signal, seq_testdata.df_signal)


@pytest.mark.smoke
def test_combinatorial(comb_testdata):
    result = featurization.featurize_combinatorial(
        comb_testdata.image,
        diameter=(9, 9, 9),
        minmass=1000,
        separation=(9, 9, 9),
        crop=(3, 3, 3),
        barcode_to_gene=comb_testdata.barcode_to_gene,
        confidence_threshold=5,
    )
    df_coords, df_signal, df_gene, df_barcode = dask.compute(*result)

    assert_eq(df_coords, comb_testdata.df_coords)
    assert_eq(df_signal, comb_testdata.df_signal)
    assert_eq(df_gene, comb_testdata.df_gene)
    assert_eq(df_barcode, comb_testdata.df_barcode)
