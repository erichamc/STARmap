"""Endpoints related to pipeline parameterization."""

import prodict  # pylint: disable=syntax-error
from flask import Blueprint, jsonify, render_template, request
from flask_wtf import FlaskForm
from wtforms import IntegerField, SelectField
from wtforms.validators import DataRequired, NumberRange

import starmap_api

PROCESSING_BP = Blueprint('processing', __name__)

class ProcessingForm(FlaskForm):
    """Form used for creating a new Image Collections."""
    collection_name = SelectField('Collection Name')
    nuclei_seg_param_group_id = SelectField('Nuclei Segmentation Params', coerce=int)

def nuclei_seg_name(p):
    return f"""
filter={p['watershed_filter_size_nm']}
smoothing={p['watershed_smoothing_size_nm']}
fill={p['watershed_fill_radius_nm']}
footprint={p['watershed_footprint_nm']}
"""

@PROCESSING_BP.route('/processings', methods=['GET', 'POST'])
def processings():
    """Endpoint for showing processing details."""
    form = ProcessingForm()
    form.collection_name.choices = [(c['collection_name'], c['collection_name'])
                                    for c in starmap_api.collection_list()]
    form.nuclei_seg_param_group_id.choices = [(p['nuclei_seg_param_group_id'], nuclei_seg_name(p))
                                              for p in starmap_api.nuclei_segmentation_params_list()]
    if request.method == 'POST':
        if not form.validate_on_submit():
            return jsonify(errors=form.errors)
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.processing_insert(data)

    base_vars = ['processing_id', 'collection_name']
    nested_vars = {
        'nuclei_seg': ['watershed_filter_size_nm',
                       'watershed_smoothing_size_nm',
                       'watershed_fill_radius_nm',
                       'watershed_footprint_nm'],
    }
    processings_fetch = starmap_api.processing_list()
    processing_list = []
    for processing_full in processings_fetch:
        processing = {var: processing_full[var] for var in base_vars}
        for group, var_list in nested_vars.items():
            processing[group] = {var: processing_full[var] for var in var_list}
        processing_list.append(processing)

    return render_template('processing_list.html', processings=processing_list, form=form)

class NucleiSegmentationForm(FlaskForm):
    """Form used for creating a new Image Collections."""
    watershed_filter_size_nm = IntegerField(
        'Watershed - Filter Size (nm)', validators=[NumberRange(min=0)],
        description='Size of initial median filtering pass (0 means no filter)')
    watershed_smoothing_size_nm = IntegerField(
        'Watershed - Smoothing Size (nm)', validators=[NumberRange(min=0)],
        description='Size of initial Gaussian smoothing pass (0 means no smoothing)')
    watershed_fill_radius_nm = IntegerField(
        'Watershed - Fill Radius (nm)', validators=[NumberRange(min=0)],
        description='Max radius of holes to fill in after thresholding (0 means no fill-in)')
    watershed_footprint_nm = IntegerField(
        'Watershed - Footprint (nm)', validators=[DataRequired(), NumberRange(min=1)],
        description='Connected-ness size when performing watershed')


@PROCESSING_BP.route('/nuclei_segmentation_params', methods=['GET', 'POST'])
def nuclei_segmentation_params():
    form = NucleiSegmentationForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            return jsonify(errors=form.errors)
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.nuclei_segmentation_params_insert(data)
    param_list = starmap_api.nuclei_segmentation_params_list()
    return render_template('nuclei_seg_params.html', param_list=param_list,
                           form=form)
