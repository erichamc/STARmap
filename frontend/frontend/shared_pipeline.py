"""Common utilities for both thick and thin section front-end code."""

import base64
import logging
import pickle
import urllib.parse
import zlib

import datajoint as dj
from flask import flash, jsonify, render_template, request
import stringcase

import shared_forms

# pylint: disable=no-member  # The dj virtual module and flask form have many runtime classes.

acq_bc = lambda: [{'text': request.view_args['acquisition_name']}]


def plist_bc():
    params_type = request.view_args['params_type']
    params_type = stringcase.titlecase(params_type)
    return [{'text': '%s Params' % params_type}]


def pget_bc():
    params_type = request.view_args['params_type']
    params_type_title = stringcase.titlecase(params_type)
    name = urllib.parse.unquote_plus(request.view_args['name'])
    return [{'text': '%s Params' % params_type_title, 'url': '../' + params_type}, {'text': name}]


def encode(key_encoded):
    return base64.urlsafe_b64encode(zlib.compress(pickle.dumps(key_encoded)))


def decode(key):
    return pickle.loads(zlib.decompress(base64.urlsafe_b64decode(key)))


def acquisition_list(models):
    form = shared_forms.AcquisitionForm()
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

    acqs = models.Acquisition.fetch(as_dict=True)
    acqs = {acq['acquisition_name']: acq for acq in acqs}

    acq_infos = models.AcquisitionDoneFile.fetch(as_dict=True, order_by='acquisition_done_file_ts')
    for acq_info in acq_infos:
        acq_info.update(acqs.get(acq_info['acquisition_name'], {}))

    return render_template('acquisition_list.html', acquisition_infos=acq_infos, form=form)


def acquisition_info(acquisition_name, models):
    restrict = {'acquisition_name': acquisition_name}
    acq_info = (models.AcquisitionDoneFile & restrict).fetch1()
    try:
        acq = (models.Acquisition & restrict).fetch1()
        acq_info.update(acq)
    except dj.errors.DataJointError:
        pass
    return acq_info


def params_list(params_type, config):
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


def params_get(params_type, name, model):
    name = urllib.parse.unquote_plus(name)
    params_name = f'{params_type}_params_name'
    params = (model & {params_name: name}).fetch1()
    return render_template('params_get.html', params_type=params_type, name=name, params=params)
