import numpy as np
from lmfit import models
from scipy import stats


def dots(chunk, tophat_selem, filter_sigma=None):
    """Remove background, using a top-hat transform followed by a Gaussian filter for background estimation.

    Tophat background is an erosion followed by a dilation.

    Runs on GPU via cupy.

    If the structuring elements is small, it can leave jagged edges, so an optional Gaussian blur
    can be applied to the background estimate.
    """
    import cupy as cp
    from cupyx.scipy import ndimage

    img = ndimage.grey_erosion(chunk, footprint=tophat_selem)
    ndimage.grey_dilation(img, footprint=tophat_selem, output=img)
    if filter_sigma:
        ndimage.gaussian_filter(img, sigma=filter_sigma, output=img)
    cp.subtract(chunk, img, out=img)
    return img


def background(chunk, seed):
    """Estimate background model as Gaussian baseline with small linear right-tail."""
    random_state = np.random.RandomState(seed)
    sample = random_state.choice(chunk.flatten(), 10_000)  # 10k samples is enough stats
    median = np.median(sample)
    mad = stats.median_abs_deviation(sample, scale="normal")

    lower = int(median - 6 * mad)
    upper = int(median + 6 * mad)

    data_cut = sample[(sample >= lower) & (sample < upper)]

    hist = np.histogram(data_cut, bins=upper - lower, range=(lower, upper))

    data_binned = hist[0]
    data_coords = hist[1][:-1]

    # TODO: Do a Poisson fit?
    signal_model = models.GaussianModel(prefix="gaus_")

    # StepModel is a soft step function that turns on a linear model for the right-tail.
    # This is especially useful for non-dots (e.g. stains like RNA or DAPI)
    bg_model = models.LinearModel(prefix="bg_") * models.StepModel(
        prefix="step_", form="logistic"
    )
    model = signal_model + bg_model

    params = model.make_params()

    # Set reasonable Gaussian starting parameters.
    params["gaus_amplitude"].set(value=10_000)
    params["gaus_amplitude"].set(min=500)
    params["gaus_center"].set(value=median)
    params["gaus_sigma"].set(value=mad)

    # Step function occurs at middle of Gaussian and does not change height.
    params["step_center"].set(expr="gaus_center")
    params["step_amplitude"].set(vary=False)
    params["step_sigma"].set(min=0)  # Function is step-up.

    # Start background as non-existant
    params["bg_intercept"].set(value=0)
    params["bg_slope"].set(value=0)

    result = model.fit(data_binned, params, x=data_coords)
    center = result.params["gaus_center"].value

    # TODO: handle bad fits better
    if result.redchi > 400:
        return median
    return center

def white_tophat(chunk, footprint, mincut):
    """Perform a white tophat filter followed by a clip of background.
    Runs on GPU via cupy.
    """
    import cupy as cp
    from cupyx.scipy import ndimage
    structure = cp.array(np.ones((footprint,footprint,footprint)).astype('bool'))
    img = ndimage.white_tophat(input=chunk, structure=structure)
    img = cp.clip(img - mincut, 0, None, out=img)
    return img

def dog(chunk, low, high, mincut):
    """Perform a difference of gaussians filter.
    Runs on GPU via cupy.
    """
    import cupy as cp
    from cupyx.scipy import ndimage
    img = ndimage.gaussian_filter(chunk, low)
    img -= ndimage.gaussian_filter(img, high)
    img = cp.clip(img - mincut, 0, None, out=img)
    return img

def dog_cpu(chunk, low, high, mincut):
    """Perform a difference of gaussians filter.
    Runs on CPU via numpy.
    """
    from scipy import ndimage
    img = ndimage.gaussian_filter(chunk, low)
    img -= ndimage.gaussian_filter(img, high)
    img = np.clip(img - mincut, 0, None, out=img)
    return img
