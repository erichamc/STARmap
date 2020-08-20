"""Endpoints related to images."""
import os

import datajoint as dj
from flask import Blueprint, Markup, redirect, render_template
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb

import shared_forms
import shared_pipeline
import thick_forms
from common import pipeline_utils

# pylint: disable=no-member  # The dj virtual module and flask form have many runtime classes.

dj.config['enable_python_native_blobs'] = True
models = dj.create_virtual_module('thick_models.py', os.environ['STARMAP_DB_PREFIX'] + '_thick')

thick_bp = Blueprint('thick_pipeline', __name__)
default_breadcrumb_root(thick_bp, '.thick')

config_dct = {
    'stitch': {
        'form': shared_forms.StitchForm,
        'model': models.StitchParams
    },
    'register': {
        'form': thick_forms.RegisterForm,
        'model': models.RegisterParams
    },
    'detect_volume': {
        'form': thick_forms.DetectVolumeForm,
        'model': models.DetectVolumeParams,
    },
    'nucleus_detect': {
        'form': thick_forms.NucleusDetectForm,
        'model': models.NucleusDetectParams,
    },
    'nucleus_segment': {
        'form': thick_forms.NucleusSegmentForm,
        'model': models.NucleusSegmentParams,
    },
    'cell_body_segment': {
        'form': thick_forms.CellBodySegmentForm,
        'model': models.CellBodySegmentParams,
    },
    'analyze': {
        'form': thick_forms.AnalyzeForm,
        'model': models.AnalyzeParams,
    },
}


@thick_bp.route('/', methods=['GET'])
@register_breadcrumb(thick_bp, '.', 'Thick Section')
def index():
    params_types = config_dct.keys()
    return render_template('thick.html', params_types=params_types)


@thick_bp.route('/pipeline')
@register_breadcrumb(thick_bp, '.pipeline', 'Pipeline')
def pipeline():
    """Endpoint for displaying the DAG of the pipeline."""
    svg = dj.Diagram(models).make_dot().create_svg().decode('utf-8')
    return render_template('pipeline.html', svg=Markup(svg))


@thick_bp.route('/acquisition_list', methods=['GET', 'POST'])
@register_breadcrumb(thick_bp, '.acquisition_list', 'Acquisitions')
def acquisition_list():
    """Endpoint for viewing and adding information on image collections."""
    return shared_pipeline.acquisition_list(models)


@thick_bp.route('/acquisition/<string:acquisition_name>', methods=['GET'])
@register_breadcrumb(thick_bp, '.acquisition_list.acquisition', '', dynamic_list_constructor=shared_pipeline.acq_bc)
def acquisition(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    acq_info = shared_pipeline.acquisition_info(acquisition_name, models)
    analyses = (models.Analyze & {'acquisition_name': acquisition_name}).fetch(as_dict=True)
    key_attrs = {a.name for a in models.Analyze.heading.attributes.values() if a.in_key}
    for analysis in analyses:
        key = {k: v for k, v in analysis.items() if k in key_attrs}
        analysis['key'] = shared_pipeline.encode(key)
    return render_template('thick_acquisition.html', acquisition_info=acq_info, analyses=analyses)


@thick_bp.route('/params/<string:params_type>', methods=['GET', 'POST'])
@register_breadcrumb(thick_bp, '.params', '', dynamic_list_constructor=shared_pipeline.plist_bc)
def params_list(params_type):
    config = config_dct[params_type]
    return shared_pipeline.params_list(params_type, config)


@thick_bp.route('/params/<string:params_type>/<string:name>', methods=['GET'])
@register_breadcrumb(thick_bp, '.params_get', '', dynamic_list_constructor=shared_pipeline.pget_bc)
def params_get(params_type, name):
    model = config_dct[params_type]['model']
    return shared_pipeline.params_get(params_type, name, model)


@thick_bp.route('/register_viz/<string:key>', methods=['GET'])
def register_viz(key):
    key = shared_pipeline.decode(key)
    url = pipeline_utils.thick_register_viz_link(models, key)
    return redirect(url)


@thick_bp.route('/segment_viz/<string:key>', methods=['GET'])
def segment_viz(key):
    key = shared_pipeline.decode(key)
    url = pipeline_utils.thick_segment_viz_link(models, key)
    return redirect(url)
