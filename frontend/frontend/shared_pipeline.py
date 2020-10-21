"""Common utilities for both thick and thin section front-end code."""

import base64
import logging
import pickle
import urllib.parse
import zlib

import datajoint as dj
from flask import flash, jsonify, render_template, request
import stringcase
from wtforms import SelectField

import shared_forms

logger = logging.getLogger(__name__)

# pylint: disable=no-member  # The dj virtual module and flask form have many runtime classes.

acq_bc = lambda: [{'text': '%(acquisition_name)s' % request.view_args}]
spec_bc = lambda: [{'text': '%(specification_params_name)s' % request.view_args}]
proc_bc = lambda: [{'text': '%(acquisition_name)s-%(specification_params_name)s' % request.view_args}]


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


def job_list(models):
    form = shared_forms.JobForm()
    if request.method == 'POST':
        if form.all_jobs.data:
            models.schema.jobs.delete()
            flash('All jobs deleted', category='success')
        else:
            (models.schema.jobs & {'status': 'error'}).delete()
            flash('Error jobs deleted', category='success')

    jobs = models.schema.jobs.fetch(as_dict=True, order_by='timestamp')
    return render_template('job_list.html', jobs=jobs, form=form)


def acquisition_list(models, kind):
    form = shared_forms.AcquisitionForm()
    if request.method == 'POST':
        if not form.validate_on_submit():
            logger.error('Form input errors: %s', form.errors)
            return jsonify(errors=form.errors), 400

        data = {
            'acquisition_name': form.acquisition_name.data,
            'acquisition_done_file': form.acquisition_done_file.data,
        }

        try:
            models.AcquisitionDoneFile.insert1(data)
        except dj.errors.DuplicateError as err:
            msg = 'Error! Attempted to insert duplicate acquisition: %s' % err
            logger.error(msg)
            return jsonify(msg), 400

        flash(f'Created new acquisition "{form.acquisition_name.data}"', category='success')

    # DataJoint does not have a left join, but this should be equivalent.
    # When the union supports secondary attributes, this can be done via two restrictions.
    query = models.Acquisition * models.Acquisition.aggr(models.Acquisition.AcquisitionRound, num_rounds='count(1)')
    acqs = query.fetch(as_dict=True)
    acqs = {acq['acquisition_name']: acq for acq in acqs}

    acq_infos = models.AcquisitionDoneFile.fetch(as_dict=True, order_by='acquisition_done_file_ts')
    for acq_info in acq_infos:
        acq_info.update(acqs.get(acq_info['acquisition_name'], {}))

    return render_template('acquisition_list.html', acquisition_infos=acq_infos, form=form, kind=kind)


def create_prefix_form(models):
    rounds = (models.Acquisition.AcquisitionRound() - models.AcquisitionRoundPrefix()).fetch('acquisition_round')
    rounds = rounds.tolist()
    if rounds:
        form = shared_forms.AcquisitionRoundPrefixForm()
        form.acquisition_round.choices = rounds
        return form
    return None


def acquisition_info(acquisition_name, models, kind):
    restrict = {'acquisition_name': acquisition_name}

    form = create_prefix_form(models)

    if request.method == 'POST':
        if not form.validate_on_submit():
            logger.error('Form input errors: %s', form.errors)
            return jsonify(errors=form.errors), 400

        data = {
            'acquisition_name': acquisition_name,
            'acquisition_round': form.acquisition_round.data,
            'acquisition_round_prefix': form.acquisition_round_prefix.data,
        }
        try:
            models.AcquisitionRoundPrefix.insert1(data)
        except dj.errors.DuplicateError as err:
            msg = 'Error! Attempted to insert duplicate acquisition round: %s' % err
            logger.error(msg)
            return jsonify(msg), 400

        flash(
            f'Created new acquisition round {form.acquisition_round.data} with prefix "{form.acquisition_round_prefix.data}"',
            category='success')

    # Recreate form, as POST may have changed rounds choices.
    form = create_prefix_form(models)

    acq_info = (models.AcquisitionDoneFile & restrict).fetch1()
    acq = (models.Acquisition & restrict).fetch(as_dict=True)
    if acq:
        acq_info['acquisition'] = acq[0]
        acq_info['prefixes'] = (models.Acquisition * models.AcquisitionRoundPrefix).fetch(as_dict=True)
        query = models.Acquisition * models.Acquisition.AcquisitionRound * models.Acquisition.AcquisitionChannel
        acq_info['channels'] = (query & restrict).fetch(as_dict=True)

    processings = ((models.Processing * models.Specification) & restrict).fetch(as_dict=True)
    return render_template('acquisition_get.html',
                           form=form,
                           acquisition_info=acq_info,
                           processings=processings,
                           kind=kind)


def params_list(params_type, config, kind):
    form = config['form']()
    model = config['params_model']
    params_name = f'{params_type}_params_name'
    params_title = stringcase.titlecase(model.table_name)

    if request.method == 'POST':
        if not form.validate_on_submit():
            logger.error('Error creating %s: %s', params_title, str(form.errors))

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
                logger.error(msg)
                flash(msg, category='danger')
            else:
                flash(f'Created new {params_title} "{form[params_name].data}"', category='success')

    pnames = list(model.heading.attributes.keys())
    plist = model.fetch(as_dict=True, order_by=params_name)
    return render_template('params_list.html',
                           params_type=params_type,
                           header=pnames,
                           params_list=plist,
                           form=form,
                           kind=kind)


def params_get(params_type, name, model):
    name = urllib.parse.unquote_plus(name)
    params_name = f'{params_type}_params_name'
    params = (model & {params_name: name}).fetch1()
    return render_template('params_get.html', params_type=params_type, name=name, params=params)


def specification_list(config_dct, models, kind):
    form = shared_forms.SpecificationForm
    has_params = False

    for data in config_dct.values():
        model = data['params_model']
        # TODO: Is there anyway to do this as a single query and avoid all these queries?
        primary_kvs = model.fetch('KEY')

        if primary_kvs:
            has_params = True
            key_val = primary_kvs[0]
            assert len(key_val) == 1, 'Params table %s has more than one key field %s' % (model.table_name, key_val)
            field_name = list(key_val.keys())[0]

            choices = []
            for key_val in primary_kvs:
                val = list(key_val.values())[0]
                choices.append((val, val))
            field = SelectField(field_name, choices=choices)
            setattr(form, field_name, field)

    if has_params:
        form = form()
    else:
        form = None

    if request.method == 'POST':
        if not form.validate_on_submit():
            logger.error('Error creating specification %s', str(form.errors))

            error_dct = {form[name].label.text: ' '.join(msgs) for name, msgs in form.errors.items()}

            errors = ['Error! Specification not created.']
            errors.extend([f'{k}: {v}' for k, v in error_dct.items()])
            flash('<br/>'.join(errors), category='danger')
        else:
            row = {k: v for k, v in form.data.items() if k != 'csrf_token'}
            try:
                models.Specification.insert1(row)
            except dj.errors.DuplicateError:
                msg = f'Error! Specification not created. Attempted to use duplicate name: {form.specification_params_name.data}'
                logger.error(msg)
                flash(msg, category='danger')
            else:
                flash(f'Created new specification "{form.specification_params_name.data}"', category='success')

    header = list(models.Specification.heading.attributes.keys())
    spec_list = models.Specification.fetch(as_dict=True)
    return render_template('specification_list.html', form=form, header=header, spec_list=spec_list, kind=kind)


# TODO: Do a single join query once all fields are unique
def specification_get(specification_params_name, config_dct, models):
    spec = (models.Specification & {'specification_params_name': specification_params_name}).fetch1()
    params = {}
    for config in config_dct.values():
        model = config['params_model']
        name = list(model.heading.attributes.keys())[0]
        params[name] = (model & spec).fetch1()
    return render_template('specification_get.html',
                           specification_params_name=specification_params_name,
                           spec=spec,
                           params=params)


def processing_list(models, kind):
    acq_choices = [k['acquisition_name'] for k in models.Acquisition.fetch('KEY')]
    spec_choices = [k['specification_params_name'] for k in models.Specification.fetch('KEY')]

    if acq_choices and spec_choices:
        form = shared_forms.ProcessingForm()
        form.acquisition_name.choices = acq_choices
        form.specification_params_name.choices = spec_choices
    else:
        form = None

    if request.method == 'POST':
        if not form.validate_on_submit():
            logger.error('Error creating processing %s', str(form.errors))
            error_dct = {form[name].label.text: ' '.join(msgs) for name, msgs in form.errors.items()}
            errors = ['Error! Processing not created.']
            errors.extend([f'{k}: {v}' for k, v in error_dct.items()])
            flash('<br/>'.join(errors), category='danger')
        else:
            row = {k: v for k, v in form.data.items() if k != 'csrf_token'}
            try:
                models.Processing.insert1(row)
            except dj.errors.DuplicateError:
                msg = 'Error! Processing not created -- it was a duplicate'
                logger.error(msg)
                flash(msg, category='danger')
            else:
                flash(f'Created new processing "{form.acquisition_name.data}" - "{form.specification_params_name.data}',
                      category='success')

    proc_list = models.Processing.fetch(as_dict=True)
    return render_template('processing_list.html', form=form, proc_list=proc_list, kind=kind)
