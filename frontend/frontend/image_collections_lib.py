""""""
import collections
import os
import re

from starmap.common import io_lib
from starmap.datajoint.pipeline_thick import AcquisitionRound, Environment, ImageCollection


GCS_RE = re.compile(r'^gs://(?P<bucket>\S+?)/(?P<path>\S+)$')
FUSION_RE = re.compile(r'^(\d{4}-\d{2}-\d{2}_\d{2}.\d{2}.\d{2})_\S+(\.done|\.bat|\.xml|_F(\d+)\.ims|_F0+_metadata\.txt)$')

NestedDict = lambda: collections.defaultdict(NestedDict)

def listdir(dirname):
    match = GCS_RE.match(dirname)
    if match:
        storage_client = io_lib.get_storage_client()
        bucket = match.group('bucket')
        path = match.group('path')
        blobs = storage_client.list_blobs(bucket, prefix=path)
        return [b.name for b in blobs]
    return os.listdir(dirname)

def pathjoin(path, *paths):
    match = GCS_RE.match(path)
    if match:
        return '/'.join([path] + paths)
    return os.path.join(path, *paths)

def insert_image_collection(name, description):
    data_dir = (Environment() & {'parameter': 'output_data_dir'}).fetch1('value')
    data_dir = pathjoin(data_dir, 'raw', name)
    filenames = listdir(data_dir)
    ic_data, file_data_list = filenames_to_info(name, description, filenames)
    insert_info(ic_data, file_data_list)

def filenames_to_info(name, description, filenames):
    info_dct = extract_info_dct(filenames)
    check_info_dct(info_dct)
    voxel_size_nm = (1000, 1000, 1000)  # TODO: Fix this
    return create_info(name, description, info_dct, voxel_size_nm)

def extract_info_dct(filenames):
    info_dct = NestedDict()
    for filename in filenames:
        match = FUSION_RE.match(filename)
        if not match:
            raise ValueError('Cannot parse filename: ' + filename)
        timestamp, ext, fov = match.groups()
        timestamp = timestamp.replace('_', ' ').replace('.', ':')
        if fov:
            fov = int(fov)
            info_dct[timestamp]['fovs'][fov] = filename
        elif ext == '.xml':
            info_dct[timestamp]['xml'] = filename
        elif ext == '.done':
            info_dct[timestamp]['done'] = filename
    return info_dct

def check_info_dct(info_dct):
    # Consistency checks
    errors = []
    num_fovs = [len(info_dct[ts]['fovs']) for ts in sorted(info_dct)]
    if len(set(num_fovs)) != 1:
        errors.append('Rounds have different #fovs: %s' % num_fovs)
    for rnd, rnd_data in sorted(info_dct.items()):
        if 'xml' not in rnd_data:
            errors.append('Missing xml file for rnd: %s' % rnd)
        if 'done' not in rnd_data:
            errors.append('Missing done file for rnd: %s' % rnd)
        fov_list = rnd_data['fovs']
        if sorted(fov_list) != list(range(len(fov_list))):
            errors.append('Round %s has non-contiguous fovs: %s' %(rnd, fov_list))
    if errors:
        raise ValueError('Inconsistencies in filenames found:\n' + '\n'.join(errors))


def create_info(name, description, info_dct, voxel_size_nm):
    ic_data = {
        'collection_name': name,
        'collection_description': description,
        'voxel_z_nm': voxel_size_nm[0],
        'voxel_y_nm': voxel_size_nm[1],
        'voxel_x_nm': voxel_size_nm[2],
        'collection_complete': True,
    }
    file_data_list = []
    for rnd, (timestamp, rnd_info) in enumerate(sorted(info_dct.items())):
        rnd_data = {'collection_name': name,
                    'round': rnd,
                    'acquisition_ts': timestamp,
                    'dapi_channel': 4,  # TODO: Fix this
                    'round_done_filename': rnd_info['done'],
                    'terastitcher_xml_filename': rnd_info['xml']}
        fov_data = [{'collection_name': name,
                     'round': rnd,
                     'fov': fov,
                     'fov_filename': fov_filename}
                    for fov, fov_filename in sorted(rnd_info['fovs'].items())
        ]
        file_data_list.append((rnd_data, fov_data))
    return ic_data, file_data_list

def insert_info(ic_data, info):
    ImageCollection().insert1(ic_data)
    for rnd_data, fov_data in info:
        AcquisitionRound().insert1(rnd_data)
        AcquisitionRound.Fov().insert(fov_data)
