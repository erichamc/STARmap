"""Endpoints related to the main index page."""

from flask import Blueprint, redirect, render_template, session
from flask.helpers import send_from_directory
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb

index_bp = Blueprint('index', __name__)
default_breadcrumb_root(index_bp, '.')


@index_bp.route('/')
@register_breadcrumb(index_bp, '.', 'StarMap')
def index():
    """Endpoint for basic landing page."""
    if 'next_url' in session:
        redirect(session['next_url'])
    return render_template('index.html')


@index_bp.route('/static/<path:path>')
def send_static(path):
    return send_from_directory('static', path)
