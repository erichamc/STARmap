import pandas as pd
import xarray as xr


def trim_zyx_min(data):
    z_min = min(len(data_rnd.z) for data_rnd in data)
    y_min = min(len(data_rnd.y) for data_rnd in data)
    x_min = min(len(data_rnd.x) for data_rnd in data)
    slices = {'z': slice(z_min), 'y': slice(y_min), 'x': slice(x_min)}
    return xr.concat([data_rnd[slices] for data_rnd in data], dim=pd.Index(range(len(data)), name='round'))
