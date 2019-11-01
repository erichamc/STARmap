"""Endpoints related to images."""

import os
import prodict  # pylint: disable=syntax-error
from flask import (Blueprint, flash, jsonify, redirect, render_template,
                   request, url_for)
from flask_wtf import FlaskForm
import pandas as pd
from wtforms import StringField, TextAreaField
from wtforms.validators import DataRequired, Length

import cloud_config
import image_collections_lib as ic_lib
from starmap.datajoint.pipeline_thick import (AcquisitionRound,
                                              CloudVolumeFov,
                                              CloudVolumeStitchedRound,
                                              Environment,
                                              ImageCollection,
                                              StitchedRound)
# Instead of the above imports, can use these to create classes directly from database.
# The downside of the code below is that IDE's do not know about the classes.
#schema = dj.schema('dev_starmap')
#schema.spawn_missing_classes()


IMAGE_COLL_BP = Blueprint('image_collections', __name__)

class ImageCollectionsForm(FlaskForm):
    """Form used for creating a new Image Collections."""
    collection_name = StringField('Collection Name',
                                  validators=[DataRequired(), Length(max=64)])
    collection_description = TextAreaField('Collection Description',
                                           validators=[DataRequired(), Length(max=1024)])


@IMAGE_COLL_BP.route('/', methods=['GET', 'POST'])
def image_collections():
    """Endpoint for viewing and adding information on image collections."""
    form = ImageCollectionsForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            return jsonify(errors=form.errors)
        data = prodict.Prodict()
        form.populate_obj(data)
        ic_lib.insert_image_collection(data.collection_name, data.collection_description)
        flash(f'Created new Collection {data["collection_name"]}', category='success')

    colls = ImageCollection().fetch(order_by='collection_ts DESC', as_dict=True)
    return render_template('image_collections_list.html', colls=colls, form=form)


@IMAGE_COLL_BP.route('/<string:collection_name>')
def image_collection(collection_name):
    """Endpoint for viewing details about a specific image collection."""
    coll = (ImageCollection() & {'collection_name': collection_name}).fetch1()
    fov_df = (AcquisitionRound.Fov & {'collection_name': collection_name}).fetch(format='frame')
    cvf_df = (CloudVolumeFov & {'collection_name': collection_name}).fetch(format='frame')
    cvr_df = (CloudVolumeStitchedRound & {'collection_name': collection_name}).fetch(format='frame')

    # TODO: Why doesn't the following work?
    # rnd_df = (AcquisitionRound +  StitchedRound + CloudVolumeStitchedRound).fetch(format='frame')
    rnd_df = AcquisitionRound().fetch(format='frame').join(
        StitchedRound().fetch(format='frame')
    ).join(
        CloudVolumeStitchedRound().fetch(format='frame')
    )

    name = coll['collection_name']
    fov_list = sorted(fov_df.index.levels[2])
    rnd_list = sorted(fov_df.index.levels[1])

    rnd_data = []
    for rnd in rnd_list:
        key = (name, rnd)
        rnd_info = rnd_df.loc[(name, rnd)]
        if key in cvr_df:
            rnd_info['viewer_url'] = url_for('image_collections.image_viewer_redirect',
                                             collection_name=collection_name, rnd=rnd)
        rnd_data.append(rnd_info)

    fov_data = []
    for fov in fov_list:
        rnd_fov_data = []
        for rnd in rnd_list:
            viewer_url = None
            if (name, rnd, fov) in cvf_df.index:
                viewer_url = url_for('image_collections.image_viewer_redirect',
                                     collection_name=collection_name, rnd=rnd, fov=fov)
            rnd_fov_data.append({'viewer_url': viewer_url})
        fov_data.append(rnd_fov_data)

    return render_template('image_collection.html', coll=coll, fov_data=fov_data, rnd_data=rnd_data)


@IMAGE_COLL_BP.route('/view/<string:collection_name>/<int:rnd>/', defaults={'fov': None})
@IMAGE_COLL_BP.route('/view/<string:collection_name>/<int:rnd>/<int:fov>')
def image_viewer_redirect(collection_name, rnd, fov):
    """Endpoint to redirect to the cloud viewer for a given FOV."""
    viewer_ip = (Environment() & {'parameter': 'viewer_ip'}).fetch1('value')

    if fov is not None:
        restrict = {'collection_name': collection_name, 'round': rnd, 'fov': fov}
        cv_fov = (CloudVolumeFov & restrict).fetch1()
        layer_name = f'{collection_name}-round{rnd:02}-fov{fov:03}'
        layer_path = cv_fov['cloud_volume_fov_path']
    else:
        restrict = {'collection_name': collection_name, 'round': rnd}
        cv_fov = (CloudVolumeStitchedRound & restrict).fetch1()
        layer_name = f'{collection_name}-round{rnd:02}-stitched'
        layer_path = cv_fov['cloud_volume_stitched_path']

    layers = [{'name': layer_name, 'path': layer_path}]
    payload = cloud_config.create_payload(layers)
    url = '%s/#!%s' % (viewer_ip, payload)
    return redirect(url)
