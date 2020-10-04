"""Website for monitoring and interacting with STARmap pipeline."""
import os
import urllib.parse

import numpy as np
import stringcase
from flask import Flask, render_template
from flask.helpers import send_from_directory
from flask_breadcrumbs import Breadcrumbs, register_breadcrumb
from flask_moment import Moment

from frontend.thick_pipeline import thick_bp
from frontend.thin_pipeline import thin_bp

app = Flask(__name__)  # pylint: disable=invalid-name
Breadcrumbs(app=app)
Moment(app)

app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY')
app.config['MOMENT_DEFAULT_FORMAT'] = 'YYYY-MM-DD HH:mm:ss'

app.register_blueprint(thick_bp, url_prefix='/thick')
app.register_blueprint(thin_bp, url_prefix='/thin')


@app.template_filter('param_get')
def param_get_filter(val):
    if val is None:
        return ''
    if isinstance(val, tuple):
        return ', '.join(str(v) for v in val)
    if isinstance(val, np.ndarray):
        text = f'array of shape {val.shape}'
        if val.size < 100_000:
            np.set_printoptions(edgeitems=40, linewidth=100000)
            return text + f': <pre>{val}</pre>'
    return val


@app.template_filter('param_list')
def param_list_filter(val):
    if val is None:
        return ''
    if isinstance(val, tuple):
        return ', '.join(str(v) for v in val)
    if isinstance(val, np.ndarray):
        return f'array of shape {val.shape}'
    return val


@app.template_filter('param_name')
def param_name_filter(val):
    if val is None:
        return ''
    suffix = '_params_name'
    if val.endswith(suffix):
        return val[:-len(suffix)]
    return val


@app.template_filter('quote_plus')
def quote_plus_filter(val):
    return urllib.parse.quote_plus(val)


@app.template_filter('titlecase')
def titlecase_filter(val):
    return stringcase.titlecase(val)


@app.template_filter('titlecasens')
def titlecasens_filter(val):
    return stringcase.titlecase(val).replace(' ', '')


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
