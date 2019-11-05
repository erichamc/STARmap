import numbers
import h5py
import numpy as np


def get_metadata(h5_file):
    """Reads a single IMS filename and returns the metadata."""

    def convert(v):
        if isinstance(v, np.ndarray) and np.issubdtype(v.dtype, np.number):
            assert len(v) == 1
            return v[0].item()

        value = v.tostring() if isinstance(v, np.ndarray) else v

        try:
            return int(value)
        except ValueError:
            try:
                return float(value)
            except ValueError:
                pass

        value = value.decode('utf-8')
        if value == 'True':
            return True
        if value == 'False':
            return False
        if value.endswith(' nm nm'):
            return convert(value[:-6])
        if value.endswith(' nm'):
            return convert(value[:-3])

        pieces = value.split(' ')
        if len(pieces) > 0:
            try:
                return [int(p) for p in pieces]
            except ValueError:
                try:
                    return [float(p) for p in pieces]
                except ValueError:
                    pass
        return value


    def extract_data(item):
        dct = {}
        for key, value in item.attrs.items():
            dct[key] = convert(value)
        if isinstance(item, h5py.Dataset):
            return None
            #return item[()].tostring()  # For later JSON serializing, need to convert from bytes to string
        for key, value in item.items():
            if key not in {'DataSet', 'Thumbnail'}:
                dct[key] = extract_data(value)
        return dct

    return extract_data(h5_file)
