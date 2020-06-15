"""Endpoints related to images."""
import logging

import datajoint as dj
from flask import Blueprint, Markup, flash, jsonify, render_template, request
from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, SelectField, StringField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

from starmap2 import thick_models

schema, models = thick_models.get_schema('dev_20200615', 'gs://starmap-dev/flask-test', 'gs://starmap-dev/flask-test')
thick_bp = Blueprint('thick_pipeline', __name__)


@thick_bp.route('', methods=['GET'])
def index():
    return render_template('thick.html')


@thick_bp.route('/pipeline')
def pipeline():
    """Endpoint for displaying the DAG of the pipeline."""
    svg = dj.Diagram(schema).make_dot().create_svg().decode('utf-8')
    return render_template('pipeline.html', svg=Markup(svg))


class AcquisitionForm(FlaskForm):
    """Form used for creating a new Acquisitions."""
    acquisition_name = StringField('Acquisition Name', validators=[DataRequired(), Length(max=256)])
    acquisition_path = StringField('Acquisition Location', validators=[DataRequired(), Length(max=2048)])


@thick_bp.route('/acquisition_list', methods=['GET', 'POST'])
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
    return render_template('acquisitions.html', acquisitions=acqs, form=form)


@thick_bp.route('/acquisition/<string:acquisition_name>', methods=['GET'])
def acquisition(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    acq = (models.Acquisition & {'acquisition_name': acquisition_name}).fetch1()
    return render_template('acquisition.html', acquistion=acq)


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


@thick_bp.route('/stitch_params/<string:stitch_params_name>', methods=['GET'])
def stitch_params(stitch_params_name):
    """Endpoint for viewing details about a specific stitch parameterization."""
    sp = (models.StitchParams & {'stitch_params_name': stitch_params_name}).fetch1()
    return render_template('stitch_params.html', stitch_params=sp)
