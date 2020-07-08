"""Endpoints related to images."""
import base64
import logging
import os
import pickle
import zlib

import datajoint as dj
from flask import Blueprint, Markup, flash, jsonify, redirect, render_template, request, url_for
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb
from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, SelectField, StringField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

from common import pipeline_utils

# pylint: disable=no-member  # The dj virtual module and flask form have many runtime classes.

models = dj.create_virtual_module('thick_models.py', os.environ['STARMAP_DB_PREFIX'] + '_thick')

thick_bp = Blueprint('thick_pipeline', __name__)
default_breadcrumb_root(thick_bp, '.thick')


@thick_bp.route('/', methods=['GET'])
@register_breadcrumb(thick_bp, '.', 'Thick Section')
def index():
    return render_template('thick.html')


@thick_bp.route('/pipeline')
@register_breadcrumb(thick_bp, '.pipeline', 'Pipeline')
def pipeline():
    """Endpoint for displaying the DAG of the pipeline."""
    svg = dj.Diagram(models).make_dot().create_svg().decode('utf-8')
    return render_template('pipeline.html', svg=Markup(svg))


class AcquisitionForm(FlaskForm):
    """Form used for creating a new Acquisitions."""
    acquisition_name = StringField('Acquisition Name', validators=[DataRequired(), Length(max=256)])
    acquisition_path = StringField('Acquisition Location', validators=[DataRequired(), Length(max=2048)])


@thick_bp.route('/acquisition_list', methods=['GET'])
@register_breadcrumb(thick_bp, '.acquisition_list', 'Acquisitions')
def acquisition_list():
    """Endpoint for viewing and adding information on image collections."""
    form = AcquisitionForm()
    # if request.method == 'POST':
    #     if not form.validate_on_submit():
    #         logging.error('Form input errors: %s', form.errors)
    #         return jsonify(errors=form.errors), 400

    #     config = {'rounds': []}
    #     models.add_acquisition(form.acquisition_name.data, form.acquisition_path.data, config)

    #     flash(f'Created new acquisition "{form.acquisition_name.data}"', category='success')

    acqs = models.Acquisition.fetch(as_dict=True, order_by='acquisition_ts')
    return render_template('acquisition_list.html', acquisitions=acqs, form=form)


acq_breadcrumb = lambda: [{'text': request.view_args['acquisition_name']}]


@thick_bp.route('/acquisition/<string:acquisition_name>', methods=['GET'])
@register_breadcrumb(thick_bp, '.acquisition_list.acquisition', '', dynamic_list_constructor=acq_breadcrumb)
def acquisition(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    acq = (models.Acquisition & {'acquisition_name': acquisition_name}).fetch1()
    analyses = (models.Analyze & {'acquisition_name': acquisition_name}).fetch(as_dict=True)

    key_attrs = {a.name for a in models.Analyze.heading.attributes.values() if a.in_key}

    for analysis in analyses:
        key = {k: v for k, v in analysis.items() if k in key_attrs}
        analysis['key'] = encode(key)

    return render_template('acquisition.html', acquistion=acq, analyses=analyses)


class StitchParamsForm(FlaskForm):
    """Form used for creating a new stitch algorithm."""
    stitch_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    algorithm = SelectField('Algorithm',
                            validators=[DataRequired()],
                            choices=[('terastitch', 'Terastitcher'),
                                     ('adjacent', 'Stitch Tiles Adjacent w/ Optional Trim'),
                                     ('single_fov', 'Extract single FOV')])
    fov = IntegerField('Single-fov FOV', validators=[Optional(), NumberRange(0)])
    stitch_channel = StringField('Stitch Channel', validators=[Optional()], filters=[lambda x: x or None])
    trim_x = IntegerField('Adjacent-Stitch Trim x-direction', validators=[Optional()])
    trim_y = IntegerField('Adjacent-Stitch Trim x-direction', validators=[Optional()])
    trim_z = IntegerField('Adjacent-Stitch Trim x-direction', validators=[Optional()])
    use_gpu = BooleanField('Use GPU for Terastitch', validators=[Optional()])


@thick_bp.route('/stitch_params_list', methods=['GET'])
@register_breadcrumb(thick_bp, '.stitch_params_list', 'Stitch Params')
def stitch_params_list():
    """Endpoint for viewing and adding stitch parameters."""
    form = StitchParamsForm()
    # if request.method == 'POST':
    #     if not form.validate_on_submit():
    #         logging.error('Form input errors: %s', form.errors)
    #         return jsonify(errors=form.errors), 400

    #     row = {k: v for k, v in form.data.items() if k != 'csrf_token'}
    #     try:
    #         models.StitchParams.insert1(row)
    #     except dj.errors.DuplicateError:
    #         msg = 'Error! Attempted to insert params with duplicate name: %s' % form.stitch_params_name.data
    #         logging.error(msg)
    #         return jsonify(msg), 400

    #     flash(f'Created new acquisition "{form.stitch_params_name.data}"', category='success')

    sp_list = models.StitchParams.fetch(as_dict=True, order_by='stitch_params_name')
    return render_template('stitch_params_list.html', stitch_params_list=sp_list, form=form)


class RegisterParamsForm(FlaskForm):
    """Form used for creating a new stitch algorithm."""
    register_params_name = StringField('Name', validators=[DataRequired(), Length(max=32)])
    round_base = IntegerField('Round to Register Against', validators=[NumberRange(0)])
    stain_base = StringField('Stain to Use for Registration', validators=[DataRequired()])
    upsample_factor = IntegerField('Upsample factor',
                                   description='Images will be registered to 1/N pixels',
                                   validators=[DataRequired()])
    depth_xy = IntegerField('Maximum XY shift allowed for a chunk', validators=[DataRequired()])


@thick_bp.route('/register_params_list', methods=['GET'])
@register_breadcrumb(thick_bp, '.register_params_list', 'Register Params')
def register_params_list():
    """Endpoint for viewing and adding registration parameters."""
    form = RegisterParamsForm()
    params_list = models.RegisterParams.fetch(as_dict=True, order_by='register_params_name')
    return render_template('register_params_list.html', params_list=params_list, form=form)


@thick_bp.route('/register_viz/<string:key>', methods=['GET'])
def register_viz(key):
    key = decode(key)
    url = pipeline_utils.thick_register_viz_link(models, key)
    return redirect(url)


@thick_bp.route('/segment_viz/<string:key>', methods=['GET'])
def segment_viz(key):
    key = decode(key)
    url = pipeline_utils.thick_segment_viz_link(models, key)
    return redirect(url)


def encode(key_encoded):
    return base64.urlsafe_b64encode(zlib.compress(pickle.dumps(key_encoded)))


def decode(key):
    return pickle.loads(zlib.decompress(base64.urlsafe_b64decode(key)))
