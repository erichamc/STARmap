"""Basic API library."""

from starmap.datajoint.pipeline_thick import (AcquisitionRound,
                                              #CloudVolumeFov,
                                              #CloudVolumeStitchedRound,
                                              Environment,
                                              ImageCollection,
                                              #NucleiSegmentationParameters,
                                              #Processing,
)

def transaction():
    return ImageCollection().connection.transaction

def collection_list():
    return ImageCollection().fetch(order_by='collection_ts DESC', as_dict=True)

def collection_get_full(collection_name):
    restrict = {'collection_name': collection_name}
    img_coll_dct = (ImageCollection() & restrict).fetch1()
    rnd_fetch = (AcquisitionRound() & restrict).fetch(order_by='round', as_dict=True)
    fov_fetch = (AcquisitionRound.Fov() & restrict).fetch(order_by=['round', 'fov'], as_dict=True)
    #cvf_df = (CloudVolumeFov & restrict).fetch(format='frame')
    #cvr_df = (CloudVolumeStitchedRound & restrict).fetch(format='frame')

    num_rounds = len(rnd_fetch)
    num_fovs = len(fov_fetch) // num_rounds
    if num_fovs * num_rounds != len(fov_fetch):
        raise ValueError('Number of rounds does not divide number of fovs: rounds=%s fovs=%s' %
                         (len(rnd_fetch), len(fov_fetch)))

    rnd_list = []
    for rnd_index, rnd_dct in enumerate(rnd_fetch):
        #rnd_key = (rnd_dct['collection_name'], rnd_dct['round'])
        rnd_has_cloud_volume = False # rnd_key in cvr_df.index
        fov_list = []
        for fov_index in range(num_fovs):
            fov_dct = fov_fetch[rnd_index * num_fovs + fov_index]
            assert fov_dct['round'] == rnd_dct['round']
            assert fov_dct['fov'] == len(fov_list)
            #fov_key = (fov_dct['collection_name'], fov_dct['round'], fov_dct['fov'])
            fov_has_cloud_volume = False # fov_key in cvf_df.index
            fov_list.append({'acquisition_round_fov': fov_dct,
                             'info': {'has_cloud_volume': fov_has_cloud_volume}})
        rnd_list.append({'acquisition_round': rnd_dct,
                         'info': {'has_cloud_volume': rnd_has_cloud_volume},
                         'acquisition_round_fov_list': fov_list})
    return {
        'image_collection': img_coll_dct,
        'acquisition_round_list': rnd_list,
    }

def collection_insert_full(coll_dct_full):
    coll_dct = coll_dct_full['image_collection']
    rnd_list = coll_dct_full['acquisition_round_list']
    collection_insert(coll_dct)
    for rnd_index, rnd_dct_full in enumerate(rnd_list):
        rnd_dct = rnd_dct_full['acquisition_round']
        rnd_dct['collection_name'] = coll_dct['collection_name']
        rnd_dct['round'] = rnd_index
        round_insert_full(rnd_dct_full)

def collection_insert(coll_dct):
    ImageCollection().insert1(coll_dct)

def round_insert_full(rnd_dct_full):
    rnd_dct = rnd_dct_full['acquisition_round']
    fov_list = rnd_dct_full['acquisition_round_fov_list']

    fov_dct_list = []
    for fov_index, fov_dct_full in enumerate(fov_list):
        fov_dct = fov_dct_full['acquisition_round_fov']
        fov_dct['collection_name'] = rnd_dct['collection_name']
        fov_dct['round'] = rnd_dct['round']
        fov_dct['fov'] = fov_index
        fov_dct_list.append(fov_dct)

    AcquisitionRound().insert1(rnd_dct)
    AcquisitionRound.Fov().insert(fov_dct_list)

def fov_cloud_volume_get(collection_name, rnd, fov):
    restrict = {'collection_name': collection_name, 'round': rnd, 'fov': fov}
    return (CloudVolumeFov & restrict).fetch1()

def round_cloud_volume_get(collection_name, rnd):
    restrict = {'collection_name': collection_name, 'round': rnd}
    return (CloudVolumeStitchedRound & restrict).fetch1()

def processing_list():
    query = (Processing * ImageCollection * NucleiSegmentationParameters)
    return query.fetch(order_by='processing_ts DESC', as_dict=True)

def processing_insert(proc_dct):
    Processing().insert1(proc_dct)

def nuclei_segmentation_params_list():
    return  NucleiSegmentationParameters().fetch(order_by='nuclei_seg_params_ts DESC', as_dict=True)

def nuclei_segmentation_params_insert(ns_dct):
    NucleiSegmentationParameters().insert1(ns_dct)

def env_param_get(name):
    return (Environment() & {'parameter': name}).fetch1('value')