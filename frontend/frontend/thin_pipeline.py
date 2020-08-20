"""Endpoints related to images."""
# TODO: Allow POST once security is setup.
import logging
import os
import urllib.parse

import datajoint as dj
import stringcase
from flask import (Blueprint, Markup, flash, jsonify, render_template, request)
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb

import thin_forms

# pylint: disable=no-member  # The dj virtual module and flask form have many runtime classes.

dj.config['enable_python_native_blobs'] = True
models = dj.create_virtual_module('thin_models.py', os.environ['STARMAP_DB_PREFIX'] + '_thin')

thin_bp = Blueprint('thin_pipeline', __name__)
default_breadcrumb_root(thin_bp, '.thin')

config_dct = {
    'stitch': {
        'form': thin_forms.StitchForm,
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
    return render_template('thin.html', params_types=params_types)


@thin_bp.route('/pipeline')
@register_breadcrumb(thin_bp, '.pipeline', 'Pipeline')
def pipeline():
    """Endpoint for displaying the DAG of the pipeline."""
    svg = dj.Diagram(models).make_dot().create_svg().decode('utf-8')
    return render_template('pipeline.html', svg=Markup(svg))


@thin_bp.route('/acquisition_list', methods=['GET', 'POST'])
@register_breadcrumb(thin_bp, '.acquisition_list', 'Acquisitions')
def acquisition_list():
    """Endpoint for viewing and adding information on image collections."""
    form = thin_forms.AcquisitionForm()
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


@thin_bp.route('/acquisition/<string:acquisition_name>', methods=['GET'])
@register_breadcrumb(thin_bp, '.acquisition_list.acquisition', '', dynamic_list_constructor=acq_breadcrumb)
def acquisition(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    acq = ((models.Acquisition * models.AcquisitionDoneFile) & {'acquisition_name': acquisition_name}).fetch1()
    return render_template('acquisition.html', acquistion=acq)


def params_list_breadcrumb():
    params_type = request.view_args['params_type']
    params_type = stringcase.titlecase(params_type)
    return [{'text': '%s Params' % params_type}]


@thin_bp.route('/params/<string:params_type>', methods=['GET', 'POST'])
@register_breadcrumb(thin_bp, '.params', '', dynamic_list_constructor=params_list_breadcrumb)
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


@thin_bp.route('/params/<string:params_type>/<string:name>', methods=['GET'])
@register_breadcrumb(thin_bp, '.params_get', '', dynamic_list_constructor=params_get_breadcrumb)
def params_get(params_type, name):
    name = urllib.parse.unquote_plus(name)
    config = config_dct[params_type]
    model = config['model']
    params_name = f'{params_type}_params_name'
    params = (model & {params_name: name}).fetch1()
    return render_template('params_get.html', params_type=params_type, name=name, params=params)
