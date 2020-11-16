"""Utilities for normalizing StarMap images for downstream processing."""
import numpy as np


def normalize_stack(data, base_channel, subsample=100_000):
    reference = data[base_channel]
    values_ref, quantiles_ref = _helper(reference, subsample)

    data_norm = []
    for idx, data_idx in enumerate(data):
        if idx == base_channel:
            data_norm.append(data_idx)
        else:
            values_idx, quantiles_idx = _helper(data_idx, subsample)
            data_norm_idx = _normalize(data_idx, values_idx, quantiles_idx, values_ref, quantiles_ref)
            data_norm.append(data_norm_idx)
    return np.stack(data_norm)


def normalize(image, reference, subsample=100_000):
    image = np.asarray(image)
    reference = np.asarray(reference)

    values_img, quantiles_img = _helper(image, subsample)
    values_ref, quantiles_ref = _helper(reference, subsample)

    return _normalize(image, values_img, quantiles_img, values_ref, quantiles_ref)


def _normalize(data, values, quantiles, base_values, base_quantiles):
    low = base_values[0]
    high = base_values[-1]

    mapping = np.interp(quantiles, base_quantiles, base_values, left=low, right=high)
    return np.interp(data, values, mapping, left=low, right=high)


def _helper(data, subsample):
    if subsample < data.size:
        data_sampled = np.random.choice(data.ravel(), subsample, replace=False)
    else:
        data_sampled = data.ravel()

    values, counts = np.unique(data_sampled, return_counts=True)
    quantiles = counts.cumsum() / data_sampled.size
    return values, quantiles
