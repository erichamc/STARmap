"""Endpoints related to images."""

import prodict  # pylint: disable=syntax-error
from flask import (Blueprint, flash, jsonify, redirect, render_template,
                   request, url_for)
from flask_wtf import FlaskForm
import pandas as pd
from wtforms import StringField, TextAreaField
from wtforms.validators import DataRequired, Length

import cloud_config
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
            return jsonify(success=False, errors=form.errors)
        data = prodict.Prodict()
        form.populate_obj(data)
        ImageCollection().insert1(data)
        flash(f'Created new Collection {form.data["collection_name"]}')
    img_colls = ImageCollection().fetch(order_by='collection_ts DESC', format='frame')
    # TODO: Why doesn't the following work?
    #rounds = (AcquisitionRound +  StitchedRound + CloudVolumeStitchedRound).fetch(format='frame')
    rounds = AcquisitionRound().fetch(format='frame').join(
        StitchedRound().fetch(format='frame')
    ).join(
        CloudVolumeStitchedRound().fetch(format='frame')
    )
    fovs = AcquisitionRound.Fov().fetch(format='frame')
    fov_count = fovs.groupby(['collection_name', 'round']).size().sort_index()
    colls = []
    for coll_name, row in img_colls.iterrows():
        round_info = []
        for rnd, rnd_row in rounds.loc[coll_name].iterrows():
            num_fov = fov_count.loc[(coll_name, rnd)]
            info = {
                'round': rnd,
                'num_fov': num_fov,
                'round_ts': rnd_row['round_ts']
            }
            for opt_field in ['stitched_image_ts', 'cloud_volume_stitched_ts']:
                if not pd.isnull(rnd_row[opt_field]):
                    info[opt_field] = rnd_row[opt_field]
            if not pd.isnull(rnd_row['cloud_volume_stitched_path']):
                info['cloud_volume_stitched_url'] = url_for(
                    'image_collections.image_viewer_redirect', collection_name=coll_name, rnd=rnd)

            round_info.append(info)
        row = {'collection_name': coll_name,
               'collection_description': row.collection_description,
               'collection_ts': row.collection_ts,
               'round_info': round_info}
        colls.append(row)

    return render_template('image_collections_list.html', colls=colls, form=form)



@IMAGE_COLL_BP.route('/<string:collection_name>', methods=['GET'])
def image_collection(collection_name):
    """Endpoint for viewing details about a specific image collection."""
    coll = (ImageCollection() & {'collection_name': collection_name}).fetch1()
    fov_data = (AcquisitionRound.Fov & {'collection_name': collection_name}).fetch(format='frame')
    cv_data = (CloudVolumeFov & {'collection_name': collection_name}).fetch(format='frame')

    name = coll['collection_name']
    fov_list = sorted(fov_data.index.levels[2])
    round_list = sorted(fov_data.index.levels[1])

    data = []
    for fov in fov_list:
        row_data = []
        for rnd in round_list:
            key = (name, rnd, fov)
            if key in cv_data.index:
                viewer_url = url_for('image_collections.image_viewer_redirect',
                                     collection_name=collection_name,
                                     rnd=rnd, fov=fov)
            else:
                viewer_url = None
            row_data.append({'viewer_url': viewer_url})
        data.append(row_data)

    return render_template('image_collection.html', coll=coll, data=data)


@IMAGE_COLL_BP.route('/view/<string:collection_name>/<int:rnd>/', defaults={'fov': None},
                     methods=['GET'])
@IMAGE_COLL_BP.route('/view/<string:collection_name>/<int:rnd>/<int:fov>', methods=['GET'])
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
