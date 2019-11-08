"""Library of common routines for multiple blueprints."""


def make_processing(processings_fetch):
    nested_vars = {
        'processing': [
            'processing_id',
        ],
        'image_collection': [
            'collection_name',
        ],
        'nuclei_seg': [
            'watershed_filter_size_nm',
            'watershed_smoothing_size_nm',
            'watershed_fill_radius_nm',
            'watershed_local_max_footprint_nm',
            'watershed_connectivity_nm',
            'nuclei_seg_areas_path',
        ],
    }
    processing_list = []
    for processing_full in processings_fetch:
        processing = {}
        for group, var_list in nested_vars.items():
            processing[group] = {var: processing_full[var] for var in var_list}
        processing_list.append(processing)
    return processing_list
