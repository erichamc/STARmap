"""Endpoints related to pipeline parameterization."""
# TODO: Derive html parameter templates from form text?

import logging

import prodict  # pylint: disable=syntax-error
from flask import Blueprint, jsonify, redirect, render_template, request
from flask_wtf import FlaskForm
from wtforms import IntegerField, SelectField, FloatField
from wtforms.validators import DataRequired, InputRequired, NumberRange

import cloud_config
import starmap_api

PROCESSING_BP = Blueprint('processing', __name__)


@PROCESSING_BP.route('/<int:processing_id>/view')
def processing_viewer_redirect(processing_id):
    """Endpoint to redirect to the cloud viewer for a specific processing."""
    layers = []

    entities = starmap_api.registered_get(processing_id)
    for entity in entities:
        collection_name = entity['collection_name']
        rnd = entity['round']
        layer_name = f'{collection_name}-rnd{rnd:02}-proc{processing_id:03}-reg'
        layer_path = entity['registered_round_path']
        layers.append({'name': layer_name, 'path': layer_path, 'shader': cloud_config.Shader.MULTI_CHANNEL})

    entity = starmap_api.nuclei_seg_get(processing_id)
    if entity:
        collection_name = entity['collection_name']
        layer_name = f'{collection_name}-proc{processing_id:03}-nucseg'
        layer_path = entity['nuc_seg_path']
        layers.append({'name': layer_name, 'path': layer_path, 'shader': cloud_config.Shader.COLORMAP_JET})

    entity = starmap_api.cellbody_seg_get(processing_id)
    if entity:
        collection_name = entity['collection_name']
        layer_name = f'{collection_name}-proc{processing_id:03}-cellbodyseg'
        layer_path = entity['cellbody_seg_path']
        layers.append({
            'name': layer_name,
            'path': layer_path,
            'shader': cloud_config.Shader.COLORMAP_JET,
            'shader_scale': 2.0
        })

    entities = starmap_api.cellbody_seg_ana_viz_get(processing_id)
    for entity in entities:
        collection_name = entity['collection_name']
        rnd = entity['round']
        layer_name = f'{collection_name}-rnd{rnd:02}-proc{processing_id:03}-cellbodysegviz'
        layer_path = entity['cellbody_seg_ana_viz_path']
        layers.append({'name': layer_name, 'path': layer_path, 'shader': cloud_config.Shader.MULTI_CHANNEL})

    viewer_ip = starmap_api.env_param_get('viewer_ip')
    payload = cloud_config.create_payload(layers)
    url = '%s/#!%s' % (viewer_ip, payload)
    return redirect(url)


class ProcessingForm(FlaskForm):
    """Form used for creating a new processing parameterizations."""
    collection_name = SelectField('Collection Name')
    stitching_params_id = SelectField('Stitching Params', coerce=int)
    registration_params_id = SelectField('Cross-Round Registration Params', coerce=int)
    nuclei_detection_params_id = SelectField('Nuclei Detection Params', coerce=int)
    nuclei_segmentation_params_id = SelectField('Nuclei Segmentation Params', coerce=int)
    nuclei_segmentation_analysis_params_id = SelectField('Nuclei Segmentation Analysis Params', coerce=int)
    cell_body_segmentation_params_id = SelectField('CellBody Segmentation Params', coerce=int)
    cell_body_segmentation_analysis_params_id = SelectField('CellBody Segmentation Analysis Params', coerce=int)
    cell_body_segmentation_analysis_viz_params_id = SelectField('CellBody Segmentation Analysis Viz Params', coerce=int)


@PROCESSING_BP.route('', methods=['GET', 'POST'])
def processing():
    """Endpoint for showing processing details."""
    # Dropdown name given for a set of stitching parameters.
    pname = lambda params: '\n'.join('%s=%s' % (key, val) for key, val in params.items())

    def param_choices(table_name):
        key_name = f'{table_name}_params_id'
        return [(p[key_name], pname(p)) for p in starmap_api.params_list(table_name)]

    form = ProcessingForm()
    form.collection_name.choices = [(c['collection_name'], c['collection_name']) for c in starmap_api.collection_list()]

    form.stitching_params_id.choices = param_choices('stitching')
    form.registration_params_id.choices = param_choices('registration')
    form.nuclei_segmentation_params_id.choices = param_choices('nuclei_segmentation')
    form.nuclei_detection_params_id.choices = param_choices('nuclei_segmentation')
    form.nuclei_segmentation_analysis_params_id.choices = param_choices('nuclei_segmentation_analysis')
    form.cell_body_segmentation_params_id.choices = param_choices('cell_body_segmentation')
    form.cell_body_segmentation_analysis_params_id.choices = param_choices('cell_body_segmentation_analysis')
    form.cell_body_segmentation_analysis_viz_params_id.choices = param_choices('cell_body_segmentation_analysis_viz')

    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('ProcessingForm errors: %s', form.errors)
            return jsonify(errors=form.errors), 400
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.processing_insert(data)

    processing_list = starmap_api.processing_list()
    return render_template('processing_list.html', processings=processing_list, form=form)


class StitchingForm(FlaskForm):
    """Creating/Modify parameter sets for stitching algorithms."""
    stitching_method = SelectField('Method',
                                   validators=[DataRequired()],
                                   description='Algorithm for performing stitching of fields-of-view',
                                   choices=[('crop', 'Simple Edge Crop'), ('terastitcher', 'Terastitcher')])
    stitching_max_displacement_x = IntegerField('Max displacement in x-direction (px)')
    stitching_max_displacement_y = IntegerField('Max displacement in y-direction (px)')
    stitching_max_displacement_z = IntegerField('Max displacement in z-direction (px)')


@PROCESSING_BP.route('/stitching_params', methods=['GET', 'POST'])
def stitching_params():
    """Endpoint for viewing and adding parameters for nuclei segmentation algorithms."""
    form = StitchingForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('StitchingForm errors: %s', form.errors)
            return jsonify(errors=form.errors), 400
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.params_insert('stitching', data)
    param_list = starmap_api.params_list('stitching')
    return render_template('stitching_params.html', param_list=param_list, form=form)


class RegistrationParamsForm(FlaskForm):
    """Form used for new parameter sets for cross-round registration."""
    registration_method = SelectField('Method',
                                      validators=[DataRequired()],
                                      description='Algorithm for performing across-round registration',
                                      choices=[('fft_translation', 'FFT-based 3D-translations')])
    registration_base_round = IntegerField('Base Round',
                                           validators=[InputRequired()],
                                           description='Round number against which to register other rounds')
    registration_upsample_factor = IntegerField(
        'Upsample Factor',
        validators=[DataRequired()],
        description='Images will be registered to within 1 / [Upsample Factor] of a pixel.')


@PROCESSING_BP.route('/registration_params', methods=['GET', 'POST'])
def registration_params():
    """Endpoint for viewing and adding parameters for registration algorithms."""
    form = RegistrationParamsForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('RegistrationParamsForm errors: %s', form.errors)
            return jsonify(errors=form.errors), 400
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.params_insert('registration', data)
    param_list = starmap_api.params_list('registration')
    return render_template('registration_params.html', param_list=param_list, form=form)


class NucleiDetectionForm(FlaskForm):
    """Form used for creating a new parameter sets for nuclei detection algorithms."""

    nuclei_detection_median_filter_size_nm = IntegerField(
        'Median Filter Size (nm)',
        validators=[NumberRange(min=0)],
        description='Size of initial median filtering pass (0 means no filter)')
    nuclei_detection_gaussian_filter_sigma_nm = IntegerField(
        'Gaussian Smoothing Size (nm)',
        validators=[NumberRange(min=0)],
        description='Size of initial Gaussian smoothing pass (0 means no smoothing)')
    nuclei_detection_threshold_method = SelectField(
        'Method for Nuclei Pixel Detection',
        validators=[DataRequired()],
        description='Algorithm for detection of local maxima in smoothed image',
        choices=[('otsu', 'Otsu\'s method'), ('sigma_clipped', 'Sigma clipped'),
                 ('sigma_clipped_hysteresis', 'Sigma clipped with hysteresis')])
    # TODO: Require certain fields below depending on which threshold method selected.
    nuclei_detection_clip_sigma = FloatField(
        'Sigma clipping: Number of sigma',
        description=('The data will be iterated over, each time rejecting values that are less '
                     'or more than a specified number of standard deviations from a center value.'))
    nuclei_detection_hysteresis_lo_sigma = FloatField(
        'Sigma clipping hysteresis: Lower threshold (# sigma)',
        description=('If using hysteresis method, accept regions greater than lower threshold that are'
                     'connected to a region greater than higher threshold.'))
    nuclei_detection_hysteresis_hi_sigma = FloatField(
        'Sigma clipping hysteresis: Higher threshold (# sigma)',
        description='If using hysteresis method, accept all regions greater than higher threshold')
    nuclei_detection_fill_radius_nm = IntegerField(
        'Hole Fill Radius (nm)',
        validators=[NumberRange(min=0)],
        description='Max radius of holes to fill in after thresholding (0 means no fill-in)')


@PROCESSING_BP.route('/nuclei_detection_params', methods=['GET', 'POST'])
def nuclei_detection_params():
    """Endpoint for viewing and adding parameters for nuclei detection algorithms."""
    form = NucleiDetectionForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('NucleiDetectionForm errors: %s', form.errors)
            return jsonify(errors=form.errors), 400
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.params_insert('nuclei_detection', data)
    param_list = starmap_api.params_list('nuclei_detection')
    return render_template('nuclei_detection_params.html', param_list=param_list, form=form)


class NucleiSegmentationForm(FlaskForm):
    """Form used for creating a new parameter sets for nuclei segmentation algorithms."""

    nuclei_segmentation_method = SelectField('Segmentation Method',
                                             validators=[DataRequired()],
                                             description='Algorithm for performing stitching of fields-of-view',
                                             choices=[('watershed', 'Watershed')])
    nuclei_segmentation_maxima_method = SelectField('Maxima Finding Method',
                                                    validators=[DataRequired()],
                                                    choices=[('region_max',
                                                              'Region maximum (slower, searches connected regions)'),
                                                             ('local_max', 'Local maximum (faster)')])
    nuclei_segmentation_metric = SelectField('Segmentation Metric',
                                             validators=[DataRequired()],
                                             description='Metric to use for generating watershed surface',
                                             choices=[('background_distance', 'Distance to nearest background pixel'),
                                                      ('data', 'Channel intensity value')])
    nuclei_segmentation_footprint_nm = IntegerField('Maxima Search Footprint Size (nm)',
                                                    validators=[DataRequired(), NumberRange(min=1)],
                                                    description='Region size to find local maxima in smoothed image')
    nuclei_segmentation_connectivity_nm = IntegerField('Watershed Connectivity Size (nm)',
                                                       validators=[DataRequired(), NumberRange(min=1)])
    nuclei_segmentation_watershed_parallel = SelectField('Run Watershed in Parallel Mode',
                                                         choices=[(0, 'No (slower, more accurate)'),
                                                                  (1, 'Yes (faster, less accurate)')],
                                                         coerce=int)


@PROCESSING_BP.route('/nuclei_segmentation_params', methods=['GET', 'POST'])
def nuclei_segmentation_params():
    """Endpoint for viewing and adding parameters for nuclei segmentation algorithms."""
    form = NucleiSegmentationForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('NucleiSegmentationForm errors: %s', form.errors)
            return jsonify(errors=form.errors), 400
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.params_insert('nuclei_segmentation', data)
    param_list = starmap_api.params_list('nuclei_segmentation')
    return render_template('nuclei_segmentation_params.html', param_list=param_list, form=form)


class NucleiSegmentationAnalysisForm(FlaskForm):
    """Form used for creating a new parameter sets for nuclei segmentation analysis."""

    nuclei_segmentation_analysis_min_pixel_count = IntegerField(
        'Minimum pixel count for segments',
        validators=[NumberRange(min=0)],
        description='Segments with size below this limit will not be returned')


@PROCESSING_BP.route('/nuclei_segmentation_analysis_params', methods=['GET', 'POST'])
def nuclei_segmentation_analysis_params():
    """Endpoint for viewing and adding parameters for nuclei segmentation analysis."""
    form = NucleiSegmentationAnalysisForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('NucleiSegmentationAnalysisForm errors: %s', form.errors)
            return jsonify(errors=form.errors), 400
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.params_insert('nuclei_segmentation_analysis', data)
    param_list = starmap_api.params_list('nuclei_segmentation_analysis')
    return render_template('nuclei_segmentation_analysis_params.html', param_list=param_list, form=form)


class CellBodySegmentationForm(FlaskForm):
    """Creating/Modify parameter sets for cell body detection algorithms."""
    cell_body_segmentation_method = SelectField(
        'Method',
        validators=[DataRequired()],
        description='Algorithm for performing cell body detection and segmentation',
        choices=[('constant_dilation', 'Dilation by a Constant')])
    cell_body_segmentation_dilation_size_nm = IntegerField('Size of dilation (nm)')


@PROCESSING_BP.route('/cell_body_segmentation_params', methods=['GET', 'POST'])
def cell_body_segmentation_params():
    """Endpoint for viewing and adding parameters for cell body segmentation algorithms."""
    form = CellBodySegmentationForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('CellBodySegmentationForm errors: %s', form.errors)
            return jsonify(errors=form.errors), 400
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.params_insert('cell_body_segmentation', data)
    param_list = starmap_api.params_list('cell_body_segmentation')
    return render_template('cell_body_segmentation_params.html', param_list=param_list, form=form)


class CellBodySegmentationAnalysisForm(FlaskForm):
    """Creating/Modify parameter sets for cell body segmentation analysis algorithms."""
    cell_body_segmentation_analysis_method = SelectField(
        'Method',
        validators=[DataRequired()],
        description='Algorithm for performing analysis of cell body segmentation',
        choices=[('standard', 'Standard')])


@PROCESSING_BP.route('/cell_body_segmentation_analysis_params', methods=['GET', 'POST'])
def cell_body_segmentation_analysis_params():
    """Endpoint for viewing and adding parameters for cell body segmentation analysis algorithms."""
    form = CellBodySegmentationAnalysisForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('CellBodySegmentationAnalysisForm errors: %s', form.errors)
            return jsonify(errors=form.errors), 400
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.params_insert('cell_body_segmentation_analysis', data)
    param_list = starmap_api.params_list('cell_body_segmentation_analysis')
    return render_template('cell_body_segmentation_analysis_params.html', param_list=param_list, form=form)


class CellBodySegmentationAnalysisVizForm(FlaskForm):
    """Creating/Modify parameter sets for creating vizualizations of cell body segmentation analysis."""
    cell_body_segmentation_analysis_viz_method = SelectField(
        'Method',
        validators=[DataRequired()],
        description='Metric to use to scale nuclei brightness',
        choices=[
            ('cellbody_pixel_count', 'Count of significant pixels'),
            ('cellbody_pixel_sum', 'Sum of signal from significant pixels'),
        ],
    )


@PROCESSING_BP.route('/cell_body_segmentation_analysis_viz_params', methods=['GET', 'POST'])
def cell_body_segmentation_analysis_viz_params():
    """Endpoint for viewing and adding parameters for vizualizing cell body segmentation analysis."""
    form = CellBodySegmentationAnalysisVizForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('CellBodySegmentationAnalysisVizForm errors: %s', form.errors)
            return jsonify(errors=form.errors), 400
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.params_insert('cell_body_segmentation_analysis_viz', data)
    param_list = starmap_api.params_list('cell_body_segmentation_analysis_viz')
    return render_template('cell_body_segmentation_analysis_viz_params.html', param_list=param_list, form=form)
