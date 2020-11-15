import dask
import dask.array as da
import numpy as np

from starmap import dask_image_histogram_matching as histogram_matching
exposure = histogram_matching
from skimage import data
from skimage.exposure.histogram_matching import _match_cumulative_cdf as sk_match_cumulative_cdf

from skimage._shared.testing import assert_array_almost_equal, \
    assert_almost_equal

import pytest


@pytest.fixture(autouse=True)
def dask_synchronous():
    with dask.config.set(scheduler='synchronous'):
        yield


@pytest.mark.smoke
@pytest.mark.parametrize('array, template', [
    (da.arange(10, dtype=np.int16, chunks=5), da.arange(100, dtype=np.int16, chunks=10)),
    (da.random.randint(0, 10, 4, dtype=np.int16, chunks=2), da.ones(3, dtype=np.int16)),
    (
        da.from_array(np.array([1, 1, 2, 2, 3, 3], dtype=np.int8), chunks=2),
        da.from_array(np.array([4, 4, 4, 5, 5, 5], dtype=np.int8)),
    ),
])
def test_match_array_values(array, template):
    # when
    matched = histogram_matching._match_cumulative_cdf(array, template)

    expected_array = sk_match_cumulative_cdf(array.compute(), template.compute())

    # then
    assert_array_almost_equal(matched, expected_array)


class TestMatchHistogram:

    image_rgb = da.from_array(data.chelsea()[100:200, 150:250], chunks=50)
    template_rgb = da.from_array(data.astronaut()[200:300, 200:300], chunks=50)

    @pytest.mark.smoke
    @pytest.mark.parametrize('image, reference, multichannel', [(image_rgb, template_rgb, True),
                                                                (image_rgb[:, :, 0], template_rgb[:, :, 0], False)])
    def test_match_histograms(self, image, reference, multichannel):
        """Assert that pdf of matched image is close to the reference's pdf for
        all channels and all values of matched"""

        # when
        matched = exposure.match_histograms(image, reference, multichannel=multichannel)

        matched_pdf = self._calculate_image_empirical_pdf(matched)
        reference_pdf = self._calculate_image_empirical_pdf(reference)

        # then
        for channel in range(len(matched_pdf)):
            reference_values, reference_quantiles = reference_pdf[channel]
            matched_values, matched_quantiles = matched_pdf[channel]

            for i, matched_value in enumerate(matched_values):
                closest_id = (np.abs(reference_values - matched_value)).argmin()
                assert_almost_equal(matched_quantiles[i], reference_quantiles[closest_id], decimal=1)

    @pytest.mark.smoke
    @pytest.mark.parametrize('image, reference', [(image_rgb, template_rgb[:, :, :2]),
                                                  (image_rgb[:, :, :2], template_rgb)])
    def test_raises_value_error_on_channels_mismatch(self, image, reference):
        with pytest.raises(ValueError):
            exposure.match_histograms(image, reference, multichannel=True)

    @classmethod
    def _calculate_image_empirical_pdf(cls, image):
        """Helper function for calculating empirical probability density
        function of a given image for all channels"""

        if image.ndim > 2:
            image = image.transpose(2, 0, 1)
        channels = np.array(image, copy=False, ndmin=3)

        channels_pdf = []
        for channel in channels:
            channel_values, counts = np.unique(channel, return_counts=True)
            channel_quantiles = np.cumsum(counts).astype(np.float64)
            channel_quantiles /= channel_quantiles[-1]

            channels_pdf.append((channel_values, channel_quantiles))

        return np.asarray(channels_pdf)
