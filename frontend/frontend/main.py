"""Website for monitoring and interacting with STARmap pipeline."""
import os

from flask import Flask, render_template
from flask.helpers import send_from_directory
from flask_breadcrumbs import Breadcrumbs, register_breadcrumb
from flask_moment import Moment
import stringcase

from thick_pipeline import thick_bp

app = Flask(__name__)  # pylint: disable=invalid-name
Breadcrumbs(app=app)
Moment(app)

app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY')
app.config['MOMENT_DEFAULT_FORMAT'] = 'YYYY-MM-DD HH:mm:ss'

app.register_blueprint(thick_bp, url_prefix='/thick')


@app.template_filter('skipnone')
def skipnone_filter(val):
    if val is None:
        return ''
    return val


@app.template_filter('titlecase')
def titlecase_filter(val):
    return stringcase.titlecase(val)


@app.route('/')
@register_breadcrumb(app, '.', 'Home')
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
