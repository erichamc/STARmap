"""Website for monitoring and interacting with STARmap pipeline."""
import os

from flask import Flask, render_template
from flask.helpers import send_from_directory

from image_collections import IMAGE_COLL_BP
from jobs import JOBS_BP
from pipeline import PIPELINE_BP
from processing import PROCESSING_BP
from parameters import PARAMETERS_BP

app = Flask(__name__)  # pylint: disable=invalid-name
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY')
app.register_blueprint(IMAGE_COLL_BP, url_prefix='/image_collections')
app.register_blueprint(JOBS_BP, url_prefix='/jobs')
app.register_blueprint(PIPELINE_BP, url_prefix='/pipeline')
app.register_blueprint(PROCESSING_BP, url_prefix='/processing')
app.register_blueprint(PARAMETERS_BP, url_prefix='/parameters')


@app.route('/')
def index():
    """Endpoint for basic landing page."""
    return render_template('index.html')


@app.route('/static/<path:path>')
def send_static(path):
    return send_from_directory('static', path)


if __name__ == '__main__':
    # Only for debugging while developing.
    # Production will run the app directly, without calling main.
    app.run(host='0.0.0.0', debug=True, port=80)
