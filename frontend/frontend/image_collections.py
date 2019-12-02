"""Endpoints related to images."""
import logging

from flask import (Blueprint, flash, jsonify, redirect, render_template, request, url_for)
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField
from wtforms.validators import DataRequired, Length

import cloud_config
import image_collections_lib as ic_lib
import starmap_api

IMAGE_COLL_BP = Blueprint('image_collections', __name__)


class ImageCollectionsForm(FlaskForm):
    """Form used for creating a new Image Collections."""
    collection_name = StringField('Collection Name', validators=[DataRequired(), Length(max=256)])
    collection_location = StringField('Collection Location', validators=[DataRequired(), Length(max=1024)])
    collection_description = TextAreaField('Collection Description', validators=[DataRequired(), Length(max=1024)])


@IMAGE_COLL_BP.route('', methods=['GET', 'POST'])
def image_collections():
    """Endpoint for viewing and adding information on image collections."""
    form = ImageCollectionsForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('Form input errors: %s', form.errors)
            return jsonify(errors=form.errors), 400
        ic_data = ic_lib.parse_image_files(form.collection_name.data, form.collection_description.data,
                                           form.collection_location.data)
        with starmap_api.transaction():
            starmap_api.collection_insert_full(ic_data)
        flash(f'Created new collection "{form.collection_name.data}"', category='success')

    colls = starmap_api.collection_list()
    return render_template('image_collections_list.html', colls=colls, form=form)


@IMAGE_COLL_BP.route('/<string:collection_name>')
def image_collection(collection_name):
    """Endpoint for viewing details about a specific image collection."""
    coll_dct_full = starmap_api.collection_get_full(collection_name)

    rnd_list = coll_dct_full['acquisition_round_list']
    for rnd_dct_full in rnd_list:
        rnd_dct = rnd_dct_full['acquisition_round']
        if rnd_dct.get('stitched_path'):
            rnd_dct['cloud_volume_url'] = url_for('image_collections.image_viewer_redirect',
                                                  collection_name=rnd_dct['collection_name'],
                                                  rnd=rnd_dct['round'])
        fov_list = rnd_dct_full['acquisition_round_fov_list']
        for fov_dct_full in fov_list:
            fov_dct = fov_dct_full['acquisition_round_fov']
            if fov_dct.get('fov_path'):
                fov_dct['cloud_volume_url'] = url_for('image_collections.image_viewer_redirect',
                                                      collection_name=fov_dct['collection_name'],
                                                      rnd=fov_dct['round'],
                                                      fov=fov_dct['fov'])
    proc_list = coll_dct_full['processing_list']
    for proc_dct in proc_list:
        proc_dct['cloud_volume_url'] = url_for('processing.processing_viewer_redirect',
                                               processing_id=proc_dct['processing_id'])

    return render_template('image_collection.html', coll_full=coll_dct_full)


@IMAGE_COLL_BP.route('<string:collection_name>/<int:rnd>/view', defaults={'fov': None})
@IMAGE_COLL_BP.route('<string:collection_name>/<int:rnd>/<int:fov>/view')
def image_viewer_redirect(collection_name, rnd, fov):
    """Endpoint to redirect to the cloud viewer for a given FOV."""
    if fov is not None:
        cloud_volume = starmap_api.fov_cloud_volume_get(collection_name, rnd, fov)
        layer_name = f'{collection_name}-round{rnd:02}-fov{fov:03}'
        layer_path = cloud_volume['fov_path']
    else:
        cloud_volume = starmap_api.round_cloud_volume_get(collection_name, rnd)
        layer_name = f'{collection_name}-round{rnd:02}-stitched'
        layer_path = cloud_volume['stitched_path']

    viewer_ip = starmap_api.env_param_get('viewer_ip')
    layers = [{'name': layer_name, 'path': layer_path, 'shader': cloud_config.Shader.MULTI_CHANNEL}]
    payload = cloud_config.create_payload(layers)
    url = '%s/#!%s' % (viewer_ip, payload)
    return redirect(url)
