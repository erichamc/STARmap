"""Endpoints related to images."""

from flask import (Blueprint, flash, jsonify, redirect, render_template,
                   request, url_for)
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField
from wtforms.validators import DataRequired, Length

import cloud_config
import image_collections_lib as ic_lib
import starmap_api


IMAGE_COLL_BP = Blueprint('image_collections', __name__)

class ImageCollectionsForm(FlaskForm):
    """Form used for creating a new Image Collections."""
    collection_name = StringField('Collection Name',
                                  validators=[DataRequired(), Length(max=64)])
    collection_location = StringField('Collection Location',
                                      validators=[DataRequired(), Length(max=1024)])
    collection_description = TextAreaField('Collection Description',
                                           validators=[DataRequired(), Length(max=1024)])


@IMAGE_COLL_BP.route('/', methods=['GET', 'POST'])
def image_collections():
    """Endpoint for viewing and adding information on image collections."""
    form = ImageCollectionsForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            return jsonify(errors=form.errors)
        ic_data = ic_lib.parse_image_files(form.collection_name.data,
                                           form.collection_description.data,
                                           form.collection_location.data)
        with starmap_api.transaction():
            starmap_api.collection_insert_full(ic_data)
        flash(f'Created new Collection {form.collection_name.data}', category='success')

    colls = starmap_api.collection_list()
    return render_template('image_collections_list.html', colls=colls, form=form)


@IMAGE_COLL_BP.route('/<string:collection_name>')
def image_collection(collection_name):
    """Endpoint for viewing details about a specific image collection."""
    coll_dct_full = starmap_api.collection_get_full(collection_name)

    proc_list = coll_dct_full['processing_list']
    for proc_dct_full in proc_list:
        proc_dct = proc_dct_full['processing']
        proc_dct_full['info'] = {
            'cloud_volume_url': url_for('image_collections.processing_viewer_redirect',
                                        collection_name=coll_dct_full['image_collection']['collection_name'],
                                        processing_id=proc_dct['processing_id'])
        }

    rnd_list = coll_dct_full['acquisition_round_list']
    for rnd_dct_full in rnd_list:
        rnd_dct = rnd_dct_full['acquisition_round']

        rnd_info = rnd_dct_full['info']
        if rnd_info.get('has_cloud_volume'):
            rnd_info['cloud_volume_url'] = url_for('image_collections.image_viewer_redirect',
                                                   collection_name=rnd_dct['collection_name'],
                                                   rnd=rnd_dct['round'])
        fov_list = rnd_dct_full['acquisition_round_fov_list']
        for fov_dct_full in fov_list:
            fov_dct = fov_dct_full['acquisition_round_fov']
            fov_info = fov_dct_full['info']
            if fov_info.get('has_cloud_volume'):
                fov_info['cloud_volume_url'] = url_for('image_collections.image_viewer_redirect',
                                                       collection_name=fov_dct['collection_name'],
                                                       rnd=fov_dct['round'], fov=fov_dct['fov'])
    return render_template('image_collection.html', coll_full=coll_dct_full)

@IMAGE_COLL_BP.route('/view/<string:collection_name>/<int:rnd>/', defaults={'fov': None})
@IMAGE_COLL_BP.route('/view/<string:collection_name>/<int:rnd>/<int:fov>')
def image_viewer_redirect(collection_name, rnd, fov):
    """Endpoint to redirect to the cloud viewer for a given FOV."""
    if fov is not None:
        cloud_volume = starmap_api.fov_cloud_volume_get(collection_name, rnd, fov)
        layer_name = f'{collection_name}-round{rnd:02}-fov{fov:03}'
        layer_path = cloud_volume['cloud_volume_fov_path']
    else:
        cloud_volume = starmap_api.round_cloud_volume_get(collection_name, rnd)
        layer_name = f'{collection_name}-round{rnd:02}-stitched'
        layer_path = cloud_volume['cloud_volume_round_path']

    viewer_ip = starmap_api.env_param_get('viewer_ip')
    layers = [{'name': layer_name, 'path': layer_path,
               'shader': cloud_config.Shader.MULTI_ROUND}]
    payload = cloud_config.create_payload(layers)
    url = '%s/#!%s' % (viewer_ip, payload)
    return redirect(url)

@IMAGE_COLL_BP.route('/processing/view/<string:collection_name>/<int:processing_id>')
def processing_viewer_redirect(collection_name, processing_id):
    """Endpoint to redirect to the cloud viewer for a specific processing."""
    cloud_volumes = starmap_api.nuclei_seg_cloud_volume_get(collection_name, processing_id)

    layers = []
    for cloud_volume in cloud_volumes:
        rnd = cloud_volume['round']
        layer_name = f'{collection_name}-processing{processing_id:03}-rnd{rnd:02}'
        layer_path = cloud_volume['nuclei_seg_areas_path']
        layers.append({'name': layer_name, 'path': layer_path,
                       'shader': cloud_config.Shader.COLORMAP_JET})

    viewer_ip = starmap_api.env_param_get('viewer_ip')
    payload = cloud_config.create_payload(layers)
    url = '%s/#!%s' % (viewer_ip, payload)
    return redirect(url)
