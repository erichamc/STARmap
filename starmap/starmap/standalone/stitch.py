"""Run stitching as a standalone script."""

import logging
from starmap.common import stitching


def main():
    """Do basic setup and then run stitching."""
    setup()
    stitch()


def setup():
    """Setup logging."""
    log_fmt = '%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)s:%(lineno)s %(message)s'
    logging.basicConfig(format=log_fmt, datefmt='%Y-%m-%d %H:%M:%S', level=logging.INFO)


def stitch():
    """Run stitching with hard-coded test parameters."""
    xml_filename = ('/media/ssd/data/foo/20191009OFC2_STARmap_DAPI-RFP/'
                    '2019-11-25_01.08.33_20191009OFC2_STARmap_DAPI-RFP.xml')
    dapi_channel = 0
    voxel_size_zyx_nm = [2, 1, 1]
    path = '/media/ssd/data/testing/stitching'
    dset_name = 'test_stitch'
    params = {'stitching_method': 'crop'}
    stitching.run(xml_filename, dapi_channel, voxel_size_zyx_nm, path, dset_name, params)


if __name__ == '__main__':
    main()
