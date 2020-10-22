"""Endpoints related to images."""
import collections
import os

import datajoint as dj
from flask import Blueprint, Markup, redirect, render_template
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb

import shared_forms
import shared_pipeline
import thick_forms

# pylint: disable=no-member  # The dj virtual module and flask form have many runtime classes.

dj.config['enable_python_native_blobs'] = True
models = dj.create_virtual_module('thick_models.py', os.environ['STARMAP_DB_PREFIX'] + '_thick')

thick_bp = Blueprint('thick_pipeline', __name__)
default_breadcrumb_root(thick_bp, '.thick')

config_dct = collections.OrderedDict({
    'tiff_stack': {
        'form': thick_forms.TiffStackForm,
        'params_model': models.TiffStackParams
    },
    'preprocess': {
        'form': thick_forms.PreprocessForm,
        'params_model': models.PreprocessParams
    },
    'stitch': {
        'form': shared_forms.StitchForm,
        'params_model': models.StitchParams
    },
    'register': {
        'form': thick_forms.RegisterForm,
        'params_model': models.RegisterParams
    },
    'nucleus_segment': {
        'form': thick_forms.NucleusSegmentForm,
        'params_model': models.NucleusSegmentParams,
    },
    'cell_segment': {
        'form': thick_forms.CellSegmentForm,
        'params_model': models.CellSegmentParams,
    },
    'cell_expand': {
        'form': thick_forms.CellExpandForm,
        'params_model': models.CellExpandParams,
    },
    'analyze': {
        'form': thick_forms.AnalyzeForm,
        'params_model': models.AnalyzeParams,
    },
})


@thick_bp.route('/', methods=['GET'])
@register_breadcrumb(thick_bp, '.', 'Thick Section')
def index():
    params_types = config_dct.keys()
    return render_template('pipeline.html', params_types=params_types, name='Thick', kind='thick_pipeline')


@thick_bp.route('/jobs_list', methods=['GET', 'POST'])
@register_breadcrumb(thick_bp, '.jobs_list', 'Jobs')
def job_list():
    return shared_pipeline.job_list(models)


@thick_bp.route('/pipeline_diagram')
@register_breadcrumb(thick_bp, '.pipeline', 'Pipeline')
def pipeline_diagram():
    """Endpoint for displaying the DAG of the pipeline."""
    svg = dj.Diagram(models).make_dot().create_svg().decode('utf-8')
    return render_template('pipeline_diagram.html', svg=Markup(svg))


@thick_bp.route('/acquisition_list', methods=['GET', 'POST'])
@register_breadcrumb(thick_bp, '.acquisition_list', 'Acquisitions')
def acquisition_list():
    """Endpoint for viewing and adding information on image collections."""
    return shared_pipeline.acquisition_list(models, kind='thick_pipeline')


@thick_bp.route('/acquisition/<string:acquisition_name>', methods=['GET', 'POST'])
@register_breadcrumb(thick_bp, '.acquisition_list.acquisition', '', dynamic_list_constructor=shared_pipeline.acq_bc)
def acquisition_get(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    return shared_pipeline.acquisition_info(acquisition_name, models, kind='thick_pipeline')


@thick_bp.route('/params/<string:params_type>', methods=['GET', 'POST'])
@register_breadcrumb(thick_bp, '.params', '', dynamic_list_constructor=shared_pipeline.plist_bc)
def params_list(params_type):
    config = config_dct[params_type]
    return shared_pipeline.params_list(params_type, config, kind='thick_pipeline')


@thick_bp.route('/params/<string:params_type>/<string:name>', methods=['GET'])
@register_breadcrumb(thick_bp, '.params_get', '', dynamic_list_constructor=shared_pipeline.pget_bc)
def params_get(params_type, name):
    model = config_dct[params_type]['params_model']
    return shared_pipeline.params_get(params_type, name, model)


@thick_bp.route('/specification_list', methods=['GET', 'POST'])
@register_breadcrumb(thick_bp, '.specification_list', 'Specification List')
def specification_list():
    return shared_pipeline.specification_list(config_dct, models, kind='thick_pipeline')


@thick_bp.route('/specification/<string:specification_params_name>', methods=['GET'])
@register_breadcrumb(thick_bp, '.specification', '', dynamic_list_constructor=shared_pipeline.spec_bc)
def specification_get(specification_params_name):
    return shared_pipeline.specification_get(specification_params_name, config_dct, models)


@thick_bp.route('/processing_list', methods=['GET', 'POST'])
@register_breadcrumb(thick_bp, '.processing_list', 'Processing List')
def processing_list():
    return shared_pipeline.processing_list(models, kind='thick_pipeline')


@thick_bp.route('/processing_get/<string:acquisition_name>/<string:specification_params_name>', methods=['GET'])
@register_breadcrumb(thick_bp, '.processing', '', dynamic_list_constructor=shared_pipeline.proc_bc)
def processing_get(acquisition_name, specification_params_name):
    restrict = {'acquisition_name': acquisition_name, 'specification_params_name': specification_params_name}
    key = ((models.Specification * models.Processing) & restrict).fetch1()
    has_stitch_viz = len(models.StitchVizLink & key)
    has_reg_viz = len(models.RegisterVizLink & key)
    has_seg_viz = len(models.SegmentVizLink & key)
    return render_template('processing_get_thick.html',
                           key=key,
                           encoded_key=shared_pipeline.encode(key),
                           has_stitch_viz=has_stitch_viz,
                           has_reg_viz=has_reg_viz,
                           has_seg_viz=has_seg_viz)


@thick_bp.route('/stitch_viz/<string:key>', methods=['GET'])
def stitch_viz(key):
    key = shared_pipeline.decode(key)
    try:
        link = (models.StitchVizLink & key).fetch1('stitch_viz_link')
    except dj.DataJointError as err:
        return 'Link not available: %s\n%s' % (key, err), 500
    return redirect(link)


@thick_bp.route('/register_viz/<string:key>', methods=['GET'])
def register_viz(key):
    key = shared_pipeline.decode(key)
    try:
        link = (models.RegisterVizLink & key).fetch1('register_viz_link')
    except dj.DataJointError as err:
        return 'Link not available: %s\n%s' % (key, err), 500
    return redirect(link)


@thick_bp.route('/segment_viz/<string:key>', methods=['GET'])
def segment_viz(key):
    key = shared_pipeline.decode(key)
    try:
        link = (models.SegmentVizLink & key).fetch1('segment_viz_link')
    except dj.DataJointError as err:
        return 'Link not available: %s\n%s' % (key, err), 500
    return redirect(link)
