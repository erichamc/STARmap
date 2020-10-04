"""Website for monitoring and interacting with STARmap pipeline."""
import os
import urllib.parse

import numpy as np
import stringcase
from flask import abort, Flask, redirect, request, session, url_for
from flask_breadcrumbs import Breadcrumbs
from flask_dance.contrib.google import make_google_blueprint, google
from flask_moment import Moment

from frontend.index import index_bp
from frontend.thick_pipeline import thick_bp
from frontend.thin_pipeline import thin_bp

# For testing locally without https
os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'

app = Flask(__name__)  # pylint: disable=invalid-name
Breadcrumbs(app=app)
Moment(app)

app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY')
app.config['MOMENT_DEFAULT_FORMAT'] = 'YYYY-MM-DD HH:mm:ss'


# The before_request setup needs to happen *before* the blueprint is registered below.
@index_bp.before_request
@thick_bp.before_request
@thin_bp.before_request
def check_valid_login():
    print('hi')
    if not google.authorized:
        session['next_url'] = request.url
        return redirect(url_for('google.login'))
    resp = google.get('/oauth2/v1/userinfo')
    if not resp.ok:
        abort(401)
    data = resp.json()
    if data['hd'] != hosted_domain:
        abort(401)
    if data['email'].split('@')[0] not in allowed_users:
        abort(403)


app.register_blueprint(index_bp)
app.register_blueprint(thick_bp, url_prefix='/thick')
app.register_blueprint(thin_bp, url_prefix='/thin')

hosted_domain = 'stanford.edu'
allowed_users = [
    'croat',
    'deissero',
    'richman',
]
scopes = [
    'https://www.googleapis.com/auth/userinfo.email',
    'https://www.googleapis.com/auth/userinfo.profile',
    'openid',
]
google_bp = make_google_blueprint(
    client_id=os.environ['GOOGLE_CLIENT_ID'],
    client_secret=os.environ['GOOGLE_CLIENT_SECRET'],
    scope=scopes,
    hosted_domain=hosted_domain,
)
app.register_blueprint(google_bp, url_prefix='/login')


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


if __name__ == '__main__':
    # Only for debugging while developing.
    # Production will run the app directly, without calling main.
    app.run(host='0.0.0.0', debug=True, port=80)
