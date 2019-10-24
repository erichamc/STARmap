import datajoint as dj

from flask import abort
from flask import Flask
from flask import flash
from flask import jsonify
from flask import Markup
from flask import render_template
from flask import request
from flask_wtf import FlaskForm
import prodict
from wtforms import StringField
from wtforms import TextAreaField
from wtforms.validators import DataRequired
from wtforms.validators import Length

from starmap.datajoint.stitching_pipeline import schema
from starmap.datajoint.stitching_pipeline import ImageCollection
from starmap.datajoint.stitching_pipeline import AcquisitionRound
# Instead of the above imports, can use these to create classes directly from database, using the following.
# The downside of the code below is that IDE's do not know about the classes.
#import datajoint as dj
#schema = dj.schema('dev_starmap')
#schema.spawn_missing_classes()

app = Flask(__name__)
app.config.from_object('env.local_settings')

@app.route("/")
def hello():
    return "Hello World"

@app.route('/pipeline/diagram')
def pipeline_diagram():
    diagram = dj.ERD(schema)
    svg = diagram.make_dot().create_svg().decode('utf-8')
    return render_template('pipeline_diagram.html', svg=Markup(svg))

class ImageCollectionsForm(FlaskForm):
    collection_name = StringField('Collection Name', 
                                  validators=[DataRequired(), Length(max=64)])
    collection_description = TextAreaField('Collection Description', 
                                           validators=[DataRequired(), Length(max=1024)])

@app.route('/image_collections', methods=['GET', 'POST'])
def image_collections():
    form = ImageCollectionsForm()
    if request.method == 'POST':        
        if not form.validate_on_submit():
            return jsonify(success=False, errors=form.errors)
        data = prodict.Prodict()
        form.populate_obj(data)
        ImageCollection().insert1(data)
        flash(f'Created new Collection {form.data["collection_name"]}')
    colls = (ImageCollection * AcquisitionRound).fetch(order_by='collection_ts DESC', as_dict=True)
    print(colls)
    return render_template('image_collections_list.html', colls=colls, form=form)


@app.route('/image_collections/<string:collection_name>', methods=['GET'])
def image_collection(collection_name, methods=['GET']):
    result = (ImageCollection() & {'collection_name': collection_name}).fetch1()
    return jsonify(result)

if __name__ == '__main__':
    # Only for debugging while developing.
    # Production will run the app directly, without calling main.
    app.run(host='0.0.0.0', debug=True, port=80)
