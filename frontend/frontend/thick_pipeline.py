"""Endpoints related to images."""
import logging

import datajoint as dj
from flask import Blueprint, flash, jsonify, Markup, render_template, request
from flask_wtf import FlaskForm
from wtforms import StringField
from wtforms.validators import DataRequired, Length

from starmap2 import thick_models

schema, models = thick_models.get_schema('prod_20200607', 'gs://starmap-dev/flask-test', 'gs://starmap-dev/flask-test')
thick_bp = Blueprint('thick_pipeline', __name__)


class AcquisitionForm(FlaskForm):
    """Form used for creating a new Acquisitions."""
    acquisition_name = StringField('Acquisition Name', validators=[DataRequired(), Length(max=256)])
    acquisition_path = StringField('Acquisition Location', validators=[DataRequired(), Length(max=2048)])


@thick_bp.route('', methods=['GET'])
def index():
    return render_template('thick.html')


@thick_bp.route('/acquisitions', methods=['GET', 'POST'])
def acquisitions():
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

    acqs = models.Acquisition.fetch(as_dict=True)
    return render_template('acquisitions.html', acquisitions=acqs, form=form)


@thick_bp.route('/acquisition/<string:acquisition_name>', methods=['GET'])
def acquisition(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    acq = (models.Acquisition & {'acquisition_name': acquisition_name}).fetch1()
    return render_template('acquisition.html', acquistion=acq)


@thick_bp.route('/pipeline')
def pipeline():
    """Endpoint for displaying the DAG of the pipeline."""
    svg = dj.Diagram(schema).make_dot().create_svg().decode('utf-8')
    return render_template('pipeline.html', svg=Markup(svg))
