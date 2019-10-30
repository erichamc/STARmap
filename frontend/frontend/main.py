"""Website for monitoring and interacting with STARmap pipeline."""
import os

import datajoint as dj
from flask import (Flask, Markup, render_template)

from starmap.datajoint.pipeline_thick import SCHEMA

from image_collections import IMAGE_COLLECTIONS_BLUEPRINT
from jobs import JOBS_BLUEPRINT

# Instead of the above imports, can use these to create classes directly from database.
# The downside of the code below is that IDE's do not know about the classes.
#schema = dj.schema('dev_starmap')
#schema.spawn_missing_classes()


app = Flask(__name__)  # pylint: disable=invalid-name
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY')
app.register_blueprint(JOBS_BLUEPRINT, url_prefix='/jobs')
app.register_blueprint(IMAGE_COLLECTIONS_BLUEPRINT, url_prefix='/image_collections')


@app.route('/')
def index():
    return "Hello World"


@app.route('/pipeline/diagram')
def pipeline_diagram():
    """Endpoint for displaying the DAG of the pipeline."""
    diagram = dj.ERD(SCHEMA)
    svg = diagram.make_dot().create_svg().decode('utf-8')
    return render_template('pipeline_diagram.html', svg=Markup(svg))



if __name__ == '__main__':
    # Only for debugging while developing.
    # Production will run the app directly, without calling main.
    app.run(host='0.0.0.0', debug=True, port=80)
