"""Endpoints related to images."""
import logging
import os

import datajoint as dj
from flask import Blueprint, Markup, flash, jsonify, render_template, request
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb
from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, SelectField, StringField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

models = dj.create_virtual_module('thick_models.py', os.environ['STARMAP_DB_PREFIX'] + '_thick')
# pylint: disable=no-member  # The virtual module has many runtime classes.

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


@thick_bp.route('/acquisition_list', methods=['GET', 'POST'])
@register_breadcrumb(thick_bp, '.acquisition_list', 'Acquisitions')
def acquisition_list():
    """Endpoint for viewing and adding information on image collections."""
    form = AcquisitionForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            # pylint: disable=no-member
            logging.error('Form input errors: %s', form.errors)
            return jsonify(errors=form.errors), 400

        config = {'rounds': []}
        models.add_acquisition(form.acquisition_name.data, form.acquisition_path.data, config)

        flash(f'Created new acquisition "{form.acquisition_name.data}"', category='success')

    acqs = models.Acquisition.fetch(as_dict=True, order_by='acquisition_ts')
    print('hi')
    print(len(acqs))
    return render_template('acquisition_list.html', acquisitions=acqs, form=form)


acq_breadcrumb = lambda: [{'text': request.view_args['acquisition_name']}]


@thick_bp.route('/acquisition/<string:acquisition_name>', methods=['GET'])
@register_breadcrumb(thick_bp, '.acquisition_list.acquisition', '', dynamic_list_constructor=acq_breadcrumb)
def acquisition(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    acq = (models.Acquisition & {'acquisition_name': acquisition_name}).fetch1()
    analyses = (models.Analyze & {'acquisition_name': acquisition_name}).fetch(as_dict=True)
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


@thick_bp.route('/stitch_params_list', methods=['GET', 'POST'])
@register_breadcrumb(thick_bp, '.stitch_params_list', 'Stitch Params')
def stitch_params_list():
    """Endpoint for viewing and adding information on image collections."""
    form = StitchParamsForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            # pylint: disable=no-member
            logging.error('Form input errors: %s', form.errors)
            return jsonify(errors=form.errors), 400

        row = {k: v for k, v in form.data.items() if k != 'csrf_token'}  # pylint: disable=no-member
        try:
            models.StitchParams.insert1(row)
        except dj.errors.DuplicateError:
            msg = 'Error! Attempted to insert params with duplicate name: %s' % form.stitch_params_name.data
            logging.error(msg)
            return jsonify(msg), 400

        flash(f'Created new acquisition "{form.stitch_params_name.data}"', category='success')

    sp_list = models.StitchParams.fetch(as_dict=True, order_by='stitch_params_name')
    return render_template('stitch_params_list.html', stitch_params_list=sp_list, form=form)


sp_breadcrumb = lambda: [{'text': request.view_args['stitch_params_name']}]


@thick_bp.route('/stitch_params/<string:stitch_params_name>', methods=['GET'])
@register_breadcrumb(thick_bp, '.stitch_params_list.stitch_params', '', dynamic_list_constructor=sp_breadcrumb)
def stitch_params(stitch_params_name):
    """Endpoint for viewing details about a specific stitch parameterization."""
    sp = (models.StitchParams & {'stitch_params_name': stitch_params_name}).fetch1()
    return render_template('stitch_params.html', stitch_params=sp)
