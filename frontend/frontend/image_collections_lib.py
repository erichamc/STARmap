"""Methods for handling Image Collections in the Frontend."""

import collections
import re

import os_lib


FUSION_RE = re.compile(r'^\S*(\d{4}-\d{2}-\d{2}_\d{2}.\d{2}.\d{2})_\S+(\.done|\.bat|\.xml|_F(\d+)\.ims|_F0+_metadata\.txt)$')

NestedDict = lambda: collections.defaultdict(NestedDict)

def parse_image_files(name, description, location):
    filenames = os_lib.listdir(location)
    return filenames_to_info(name, description, filenames)

def filenames_to_info(name, description, filenames):
    info_dct = extract_info_dct(filenames)
    check_info_dct(info_dct)
    voxel_size_nm = (2000, 1200, 1200)  # TODO: Fix this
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
    img_coll_dct = {
        'collection_name': name,
        'collection_description': description,
        'collection_complete': True,
        'voxel_z_nm': voxel_size_nm[0],
        'voxel_y_nm': voxel_size_nm[1],
        'voxel_x_nm': voxel_size_nm[2],
    }
    rnd_list = []
    for timestamp, rnd_info in sorted(info_dct.items()):
        rnd_dct = {'acquisition_ts': timestamp,
                   'dapi_channel': 4,  # TODO: Fix this
                   'round_done_filename': rnd_info['done'],
                   'terastitcher_xml_filename': rnd_info['xml']}
        fov_list = []
        for _, fov_filename in sorted(rnd_info['fovs'].items()):
            fov_dct = {'fov_filename': fov_filename}
            fov_list.append({'acquisition_round_fov': fov_dct})
        rnd_list.append({'acquisition_round': rnd_dct,
                         'acquisition_round_fov_list': fov_list})
    return {'image_collection': img_coll_dct, 'acquisition_round_list': rnd_list}
