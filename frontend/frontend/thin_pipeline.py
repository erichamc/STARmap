"""Endpoints related to images."""
import os

import datajoint as dj
from flask import Blueprint, Markup, render_template
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb

from frontend import shared_forms
from frontend import shared_pipeline
from frontend import thin_forms

# pylint: disable=no-member  # The dj virtual module and flask form have many runtime classes.

dj.config['enable_python_native_blobs'] = True
models = dj.create_virtual_module('thin_models.py', os.environ['STARMAP_DB_PREFIX'] + '_thin')

thin_bp = Blueprint('thin_pipeline', __name__)
default_breadcrumb_root(thin_bp, '.thin')

config_dct = {
    'stitch': {
        'form': shared_forms.StitchForm,
        'model': models.StitchParams
    },
    'preprocess': {
        'form': thin_forms.PreprocessForm,
        'model': models.PreprocessParams
    },
    'normalize': {
        'form': thin_forms.NormalizeForm,
        'model': models.NormalizeParams
    },
    'register': {
        'form': thin_forms.RegisterForm,
        'model': models.RegisterParams
    },
    'featurize': {
        'form': thin_forms.FeaturizeForm,
        'model': models.FeaturizeParams
    },
}


@thin_bp.route('/', methods=['GET'])
@register_breadcrumb(thin_bp, '.', 'Thin Section')
def index():
    params_types = config_dct.keys()
    return render_template('pipeline.html', params_types=params_types, name='Thin', kind='thin_pipeline')


@thin_bp.route('/pipeline_diagram')
@register_breadcrumb(thin_bp, '.pipeline', 'Pipeline')
def pipeline_diagram():
    """Endpoint for displaying the DAG of the pipeline."""
    svg = dj.Diagram(models).make_dot().create_svg().decode('utf-8')
    return render_template('pipeline_diagram.html', svg=Markup(svg))


@thin_bp.route('/acquisition_list', methods=['GET', 'POST'])
@register_breadcrumb(thin_bp, '.acquisition_list', 'Acquisitions')
def acquisition_list():
    """Endpoint for viewing and adding information on image collections."""
    return shared_pipeline.acquisition_list(models, kind='thin_pipeline')


@thin_bp.route('/acquisition/<string:acquisition_name>', methods=['GET'])
@register_breadcrumb(thin_bp, '.acquisition_list.acquisition', '', dynamic_list_constructor=shared_pipeline.acq_bc)
def acquisition_get(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    acquisition, processings = shared_pipeline.acquisition_info(acquisition_name, models)
    return render_template('acquisition_get.html',
                           acquisition=acquisition,
                           processings=processings,
                           kind='thick_pipeline')


@thin_bp.route('/params/<string:params_type>', methods=['GET', 'POST'])
@register_breadcrumb(thin_bp, '.params', '', dynamic_list_constructor=shared_pipeline.plist_bc)
def params_list(params_type):
    config = config_dct[params_type]
    return shared_pipeline.params_list(params_type, config, kind='thin_pipeline')


@thin_bp.route('/params/<string:params_type>/<string:name>', methods=['GET'])
@register_breadcrumb(thin_bp, '.params_get', '', dynamic_list_constructor=shared_pipeline.pget_bc)
def params_get(params_type, name):
    model = config_dct[params_type]['model']
    return shared_pipeline.params_get(params_type, name, model)


@thin_bp.route('/specification_list', methods=['GET', 'POST'])
@register_breadcrumb(thin_bp, '.specification_list', 'Specification List')
def specification_list():
    return shared_pipeline.specification_list(config_dct, models, kind='thin_pipeline')


@thin_bp.route('/specification/<string:specification_params_name>', methods=['GET'])
@register_breadcrumb(thin_bp, '.specification', '', dynamic_list_constructor=shared_pipeline.spec_bc)
def specification_get(specification_params_name):
    return shared_pipeline.specification_get(specification_params_name, config_dct, models)


@thin_bp.route('/processing_list', methods=['GET', 'POST'])
@register_breadcrumb(thin_bp, '.processing_list', 'Processing List')
def processing_list():
    return shared_pipeline.processing_list(models, kind='thin_pipeline')
