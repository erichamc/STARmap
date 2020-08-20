"""Endpoints related to images."""
# TODO: Allow POST once security is setup.
import base64
import logging
import os
import pickle
import urllib.parse
import zlib

import datajoint as dj
import stringcase
from flask import (Blueprint, Markup, flash, jsonify, redirect, render_template, request)
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb

import thick_forms
from common import pipeline_utils

# pylint: disable=no-member  # The dj virtual module and flask form have many runtime classes.

dj.config['enable_python_native_blobs'] = True
models = dj.create_virtual_module('thick_models.py', os.environ['STARMAP_DB_PREFIX'] + '_thick')

thick_bp = Blueprint('thick_pipeline', __name__)
default_breadcrumb_root(thick_bp, '.thick')

config_dct = {
    'stitch': {
        'form': thick_forms.StitchForm,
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
    form = thick_forms.AcquisitionForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('Form input errors: %s', form.errors)
            return jsonify(errors=form.errors), 400

        data = {
            'acquisition_name': form.acquisition_name.data,
            'acquisition_done_file': form.acquisition_done_file.data,
        }

        try:
            models.AcquisitionDoneFile.insert1(data)
        except dj.errors.DuplicateError as err:
            msg = 'Error! Attempted to insert duplicate acquisition: %s' % err
            logging.error(msg)
            return jsonify(msg), 400

        flash(f'Created new acquisition "{form.acquisition_name.data}"', category='success')

    acqs = (models.Acquisition * models.AcquisitionDoneFile).fetch(as_dict=True, order_by='acquisition_ts')
    return render_template('acquisition_list.html', acquisitions=acqs, form=form)


acq_breadcrumb = lambda: [{'text': request.view_args['acquisition_name']}]


@thick_bp.route('/acquisition/<string:acquisition_name>', methods=['GET'])
@register_breadcrumb(thick_bp, '.acquisition_list.acquisition', '', dynamic_list_constructor=acq_breadcrumb)
def acquisition(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    acq = ((models.Acquisition * models.AcquisitionDoneFile) & {'acquisition_name': acquisition_name}).fetch1()
    analyses = (models.Analyze & {'acquisition_name': acquisition_name}).fetch(as_dict=True)

    key_attrs = {a.name for a in models.Analyze.heading.attributes.values() if a.in_key}

    for analysis in analyses:
        key = {k: v for k, v in analysis.items() if k in key_attrs}
        analysis['key'] = encode(key)

    return render_template('acquisition.html', acquistion=acq, analyses=analyses)


def params_list_breadcrumb():
    params_type = request.view_args['params_type']
    params_type = stringcase.titlecase(params_type)
    return [{'text': '%s Params' % params_type}]


@thick_bp.route('/params/<string:params_type>', methods=['GET', 'POST'])
@register_breadcrumb(thick_bp, '.params', '', dynamic_list_constructor=params_list_breadcrumb)
def params_list(params_type):
    config = config_dct[params_type]
    form = config['form']()
    model = config['model']
    params_name = f'{params_type}_params_name'
    params_title = stringcase.titlecase(model.table_name)

    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('Error creating %s: %s', params_title, str(form.errors))

            error_dct = {form[name].label.text: ' '.join(msgs) for name, msgs in form.errors.items()}

            errors = [f'Error! {params_title} not created.']
            errors.extend([f'{k}: {v}' for k, v in error_dct.items()])
            flash('<br/>'.join(errors), category='danger')
        else:
            row = {k: v for k, v in form.data.items() if k != 'csrf_token'}
            try:
                model.insert1(row)
            except dj.errors.DuplicateError:
                msg = f'Error! {params_title} not created. Attempted to use duplicate name: {form[params_name].data}'
                logging.error(msg)
                flash(msg, category='danger')
            else:
                flash(f'Created new {params_title} "{form[params_name].data}"', category='success')

    pnames = list(model.heading.attributes.keys())
    plist = model.fetch(as_dict=True, order_by=params_name)
    return render_template('params_list.html', params_type=params_type, header=pnames, params_list=plist, form=form)


def params_get_breadcrumb():
    params_type = request.view_args['params_type']
    params_type_title = stringcase.titlecase(params_type)
    name = urllib.parse.unquote_plus(request.view_args['name'])
    return [{'text': '%s Params' % params_type_title, 'url': '../' + params_type}, {'text': name}]


@thick_bp.route('/params/<string:params_type>/<string:name>', methods=['GET'])
@register_breadcrumb(thick_bp, '.params_get', '', dynamic_list_constructor=params_get_breadcrumb)
def params_get(params_type, name):
    name = urllib.parse.unquote_plus(name)
    config = config_dct[params_type]
    model = config['model']
    params_name = f'{params_type}_params_name'
    params = (model & {params_name: name}).fetch1()
    return render_template('params_get.html', params_type=params_type, name=name, params=params)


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
