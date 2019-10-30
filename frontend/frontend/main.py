"""Website for monitoring and interacting with STARmap pipeline."""
import os

import datajoint as dj
import prodict  # pylint: disable=syntax-error
from flask import (Flask, Markup, flash, jsonify, render_template,
                   request)
from flask_wtf import FlaskForm
import pandas as pd
from wtforms import StringField, TextAreaField
from wtforms.validators import DataRequired, Length

from starmap.datajoint.pipeline_thick import (SCHEMA, AcquisitionRound,
                                              ImageCollection, StitchedRound,
                                              CloudVolumeFov,
                                              CloudVolumeStitchedRound)
import cloud_config

# Instead of the above imports, can use these to create classes directly from database.
# The downside of the code below is that IDE's do not know about the classes.
#schema = dj.schema('dev_starmap')
#schema.spawn_missing_classes()

app = Flask(__name__)  # pylint: disable=invalid-name
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY')


@app.route('/')
def index():
    return "Hello World"

@app.route('/pipeline/diagram')
def pipeline_diagram():
    """Endpoint for displaying the DAG of the pipeline."""
    diagram = dj.ERD(SCHEMA)
    svg = diagram.make_dot().create_svg().decode('utf-8')
    return render_template('pipeline_diagram.html', svg=Markup(svg))

class ImageCollectionsForm(FlaskForm):
    """Form used for creating a new Image Collections."""
    collection_name = StringField('Collection Name',
                                  validators=[DataRequired(), Length(max=64)])
    collection_description = TextAreaField('Collection Description',
                                           validators=[DataRequired(), Length(max=1024)])

@app.route('/image_collections', methods=['GET', 'POST'])
def image_collections():
    """Endpoing for viewing image collection details, and adding a new image collection."""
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
                layer_name = f'{coll_name}-round{rnd}-stitched'
                layer_path = rnd_row['cloud_volume_stitched_path']
                layers = [{'name': layer_name, 'path': layer_path}]
                url = cloud_config.create_url(layers)
                info['cloud_volume_stitched_url'] = url

            round_info.append(info)
        row = {'collection_name': coll_name,
               'collection_description': row.collection_description,
               'collection_ts': row.collection_ts,
               'round_info': round_info}
        colls.append(row)

    return render_template('image_collections_list.html', colls=colls, form=form)


@app.route('/image_collections/<string:collection_name>', methods=['GET'])
def image_collection(collection_name):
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
            gcs_url = cv_data.loc[key, 'cloud_volume_fov_path'] if key in cv_data.index else None
            if gcs_url:
                layer_name = f'{name}-round{rnd}-fov{fov}'
                layers = [{'name': layer_name, 'path': gcs_url}]
                viewer_url = cloud_config.create_url(layers)
            else:
                viewer_url = None
            row_data.append({'viewer_url': viewer_url})
        data.append(row_data)

    return render_template('image_collection.html', coll=coll, data=data)

if __name__ == '__main__':
    # Only for debugging while developing.
    # Production will run the app directly, without calling main.
    app.run(host='0.0.0.0', debug=True, port=80)
