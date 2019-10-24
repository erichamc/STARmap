"""Website for monitoring and interacting with STARmap pipeline."""
import datajoint as dj
import prodict  # pylint: disable=syntax-error
from datajoint.errors import QueryError
from flask import (Flask, Markup, flash, jsonify, redirect, render_template,
                   request, url_for)
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField
from wtforms.validators import DataRequired, Length

from starmap.datajoint.stitching_pipeline import (SCHEMA, AcquisitionRound,
                                                  AcquisitionRoundProcessing,
                                                  ImageCollection)

# Instead of the above imports, can use these to create classes directly from database.
# The downside of the code below is that IDE's do not know about the classes.
#import datajoint as dj
#schema = dj.schema('dev_starmap')
#schema.spawn_missing_classes()

app = Flask(__name__)  # pylint: disable=invalid-name
app.config.from_object('env.local_settings')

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
    rounds = AcquisitionRound().fetch(format='frame')
    fovs = AcquisitionRound.Fov().fetch(format='frame')
    processing = AcquisitionRoundProcessing().fetch(format='frame')
    fov_count = fovs.groupby(['collection_name', 'round']).size().sort_index()
    colls = []
    for coll_name, row in img_colls.iterrows():
        round_info = []
        for rnd, rnd_ts in rounds.loc[coll_name, 'round_ts'].iteritems():
            num_fov = fov_count.loc[(coll_name, rnd)]
            if (coll_name, rnd) in processing.index:
                processes = [row for _, row in processing.loc[coll_name, rnd].reset_index().iterrows()]
            else:
                processes = []
            round_info.append({'round': rnd, 'round_ts': rnd_ts, 'num_fov': num_fov, 'processes': processes})
        row = {'collection_name': coll_name,
               'collection_description': row.collection_description,
               'collection_ts': row.collection_ts,
               'round_info': round_info}
        colls.append(row)

    return render_template('image_collections_list.html', colls=colls, form=form)

@app.route('/pipeline/round_processing/<string:collection_name>/<int:rnd>', methods=['GET'])
def round_processing(collection_name, rnd):
    """Endpoint for starting processing on a new round of data."""
    param_group_name = 'dev'
    dct = {'collection_name': collection_name, 'round': rnd, 'param_group_name': param_group_name}
    try:
        AcquisitionRoundProcessing().insert1(dct)
    except QueryError as err:
        flash('Error: %s' % err, category='danger')
    else:
        msg = 'Processing collection="{collection_name}", round={round}, params="{param_group_name}"'.format_map(dct)
        flash(msg, category='success')
    return redirect(url_for('image_collections'))

# @app.route('/image_collections/<string:collection_name>', methods=['GET'])
# def image_collection(collection_name, methods=['GET']):
#     result = (ImageCollection() & {'collection_name': collection_name}).fetch1()
#     return jsonify(result)

if __name__ == '__main__':
    # Only for debugging while developing.
    # Production will run the app directly, without calling main.
    app.run(host='0.0.0.0', debug=True, port=80)
