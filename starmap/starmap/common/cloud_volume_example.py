"""Example script using the cloud_volume module."""
import logging
import numpy as np
import cloud_volume


def main():
    """Create a simple cloud volume for example purposes."""
    log_fmt = '%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s'
    logging.basicConfig(format=log_fmt,
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)
    data = np.ones((2, 8, 16, 16), dtype=np.uint16)
    # pylint: disable=unsubscriptable-object
    for x_index in range(data.shape[3]):
        data[:, :, :, x_index] *= x_index
    for y_index in range(data.shape[2]):
        data[:, :, y_index] += y_index
    for z_index in range(data.shape[1]):
        data[:, z_index] *= (1 + z_index)
    for c_index in range(data.shape[0]):
        data[c_index] *= (1 + c_index*c_index)
    cloud_volume.create(data, (1, 1, 1), 'gs://starmap-dev/tmp/cloud_volume_example',
                        'cloud_volume_example')

if __name__ == '__main__':
    main()
