"""Endpoints related to pipeline parameterization."""
import base64
import collections
import logging
import os
import pickle
import urllib.parse
import zlib

from bokeh import embed, layouts, plotting
import datajoint as dj
from flask import Blueprint, Markup, flash, jsonify, redirect, render_template, request
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb
import numpy as np
import stringcase
from wtforms import SelectField

import forms
import frontend_io

logger = logging.getLogger(__name__)

# pylint: disable=no-member  # The dj virtual module and flask form have many runtime classes.

dj.config['enable_python_native_blobs'] = True
models = dj.create_virtual_module('pipeline.py', os.environ['STARMAP_DB_PREFIX'] + '_starmap')

pipeline_bp = Blueprint('pipeline', __name__)
default_breadcrumb_root(pipeline_bp, '.pipeline')

config_dct = collections.OrderedDict({
    'tiff_stack': {
        'form': forms.TiffStackForm,
        'params_model': models.TiffStackParams
    },
    'preprocess': {
        'form': forms.PreprocessForm,
        'params_model': models.PreprocessParams
    },
    'stitch': {
        'form': forms.StitchForm,
        'params_model': models.StitchParams
    },
    'register_calc_stain': {
        'form': forms.RegisterCalcStainForm,
        'params_model': models.RegisterCalcStainParams
    },
    'register_calc_comb': {
        'form': forms.RegisterCalcCombForm,
        'params_model': models.RegisterCalcCombParams
    },
    'register_full': {
        'form': forms.RegisterFullForm,
        'params_model': models.RegisterFullParams
    },
    'register_shift': {
        'form': forms.RegisterShiftForm,
        'params_model': models.RegisterShiftParams
    },
    # 'normalize': {
    #     'form': forms.NormalizeForm,
    #     'params_model': models.NormalizeParams
    # },
    'featurize': {
        'form': forms.FeaturizeForm,
        'params_model': models.FeaturizeParams
    },
    'nucleus_segment': {
        'form': forms.NucleusSegmentForm,
        'params_model': models.NucleusSegmentParams,
    },
    'cell_segment': {
        'form': forms.CellSegmentForm,
        'params_model': models.CellSegmentParams,
    },
    'cell_expand': {
        'form': forms.CellExpandForm,
        'params_model': models.CellExpandParams,
    },
    'analyze': {
        'form': forms.AnalyzeForm,
        'params_model': models.AnalyzeParams,
    },
})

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


def create_prefix_form():
    rounds = (models.Acquisition.AcquisitionRound() - models.AcquisitionRoundPrefix()).fetch('acquisition_round')
    rounds = rounds.tolist()
    if rounds:
        form = forms.AcquisitionRoundPrefixForm()
        form.acquisition_round.choices = rounds
        return form
    return None


@pipeline_bp.route('/', methods=['GET'])
@register_breadcrumb(pipeline_bp, '.', 'Pipeline')
def index():
    params_types = config_dct.keys()
    return render_template('pipeline.html', params_types=params_types)


@pipeline_bp.route('/jobs_list', methods=['GET', 'POST'])
@register_breadcrumb(pipeline_bp, '.jobs_list', 'Jobs')
def job_list():
    form = forms.JobForm()
    if request.method == 'POST':
        if form.all_jobs.data:
            models.schema.jobs.delete()
            flash('All jobs deleted', category='success')
        else:
            (models.schema.jobs & {'status': 'error'}).delete()
            flash('Error jobs deleted', category='success')

    jobs = models.schema.jobs.fetch(as_dict=True, order_by='timestamp')
    return render_template('job_list.html', jobs=jobs, form=form)


@pipeline_bp.route('/pipeline_diagram')
@register_breadcrumb(pipeline_bp, '.pipeline', 'Pipeline')
def pipeline_diagram():
    """Endpoint for displaying the DAG of the pipeline."""
    svg = dj.Diagram(models).make_dot().create_svg().decode('utf-8')
    return render_template('pipeline_diagram.html', svg=Markup(svg))


@pipeline_bp.route('/acquisition_list', methods=['GET', 'POST'])
@register_breadcrumb(pipeline_bp, '.acquisition_list', 'Acquisitions')
def acquisition_list():
    """Endpoint for viewing and adding information on image collections."""
    form = forms.AcquisitionForm()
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

    return render_template('acquisition_list.html', acquisition_infos=acq_infos, form=form)


@pipeline_bp.route('/acquisition/<string:acquisition_name>', methods=['GET', 'POST'])
@register_breadcrumb(pipeline_bp, '.acquisition_list.acquisition', '', dynamic_list_constructor=acq_bc)
def acquisition_get(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    restrict = {'acquisition_name': acquisition_name}

    form = create_prefix_form()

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
    form = create_prefix_form()

    acq_info = (models.AcquisitionDoneFile & restrict).fetch1()
    acq = (models.Acquisition & restrict).fetch(as_dict=True)
    if acq:
        acq_info['acquisition'] = acq[0]
        acq_info['prefixes'] = (models.Acquisition * models.AcquisitionRoundPrefix).fetch(as_dict=True)
        query = models.Acquisition * models.Acquisition.AcquisitionRound * models.Acquisition.AcquisitionChannel
        acq_info['channels'] = (query & restrict).fetch(as_dict=True)

    processings = ((models.Processing * models.Specification) & restrict).fetch(as_dict=True)
    return render_template('acquisition_get.html', form=form, acquisition_info=acq_info, processings=processings)


@pipeline_bp.route('/params/<string:params_type>', methods=['GET', 'POST'])
@register_breadcrumb(pipeline_bp, '.params', '', dynamic_list_constructor=plist_bc)
def params_list(params_type):
    config = config_dct[params_type]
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
    return render_template('params_list.html', params_type=params_type, header=pnames, params_list=plist, form=form)


@pipeline_bp.route('/params/<string:params_type>/<string:name>', methods=['GET'])
@register_breadcrumb(pipeline_bp, '.params_get', '', dynamic_list_constructor=pget_bc)
def params_get(params_type, name):
    model = config_dct[params_type]['params_model']
    name = urllib.parse.unquote_plus(name)
    params_name = f'{params_type}_params_name'
    params = (model & {params_name: name}).fetch1()
    return render_template('params_get.html', params_type=params_type, name=name, params=params)


@pipeline_bp.route('/specification_list', methods=['GET', 'POST'])
@register_breadcrumb(pipeline_bp, '.specification_list', 'Specification List')
def specification_list():
    form = forms.SpecificationForm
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
    return render_template('specification_list.html', form=form, header=header, spec_list=spec_list)


@pipeline_bp.route('/specification/<string:specification_params_name>', methods=['GET'])
@register_breadcrumb(pipeline_bp, '.specification', '', dynamic_list_constructor=spec_bc)
def specification_get(specification_params_name):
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


@pipeline_bp.route('/processing_list', methods=['GET', 'POST'])
@register_breadcrumb(pipeline_bp, '.processing_list', 'Processing List')
def processing_list():
    acq_choices = [k['acquisition_name'] for k in models.Acquisition.fetch('KEY')]
    spec_choices = [k['specification_params_name'] for k in models.Specification.fetch('KEY')]

    if acq_choices and spec_choices:
        form = forms.ProcessingForm()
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
    return render_template('processing_list.html', form=form, proc_list=proc_list)


@pipeline_bp.route('/processing_get/<string:acquisition_name>/<string:specification_params_name>', methods=['GET'])
@register_breadcrumb(pipeline_bp, '.processing', '', dynamic_list_constructor=proc_bc)
def processing_get(acquisition_name, specification_params_name):
    restrict = {'acquisition_name': acquisition_name, 'specification_params_name': specification_params_name}
    key = ((models.Specification * models.Processing) & restrict).fetch1()

    has_stitch_viz = len(models.StitchVizLink & key)

    reg_key = lambda r: encode({**key, 'acquisition_round': r})
    reg_rnds = (models.RegisterRound & key).fetch('acquisition_round')
    reg_rnds = {r: reg_key(r) for r in reg_rnds}

    has_reg_viz = len(models.RegisterVizLink & key)
    has_seg_viz = len(models.SegmentVizLink & key)
    return render_template('processing_get.html',
                           key=key,
                           encoded_key=encode(key),
                           has_stitch_viz=has_stitch_viz,
                           reg_rnds=reg_rnds,
                           has_reg_viz=has_reg_viz,
                           has_seg_viz=has_seg_viz)


@pipeline_bp.route('/stitch_viz/<string:key>', methods=['GET'])
def stitch_viz(key):
    key = decode(key)
    try:
        link = (models.StitchVizLink & key).fetch1('stitch_viz_link')
    except dj.DataJointError as err:
        return 'Link not available: %s\n%s' % (key, err), 500
    return redirect(link)


@pipeline_bp.route('/register_qa/<string:key>', methods=['GET'])
@register_breadcrumb(pipeline_bp, '.register_qa', 'Register QA')
def register_qa(key):
    key = decode(key)
    try:
        path = (models.RegisterFullRound & key).fetch1('register_full_round_path')
    except dj.DataJointError as err:
        return 'Register qa not available: %s\n%s' % (key, err), 500

    script, div = None, None
    if path:
        data = frontend_io.read_array(path).chunk(-1).compute().data
        assert data.shape[0] == 1
        assert data.shape[1] == 1
        assert data.shape[4] == 5

        plots = []
        x_range, y_range = None, None
        for idx, dim in enumerate(['z', 'y', 'x']):
            plot = plotting.figure(title=f'{dim} shifts',
                                   tooltips=[('x_block', '$x{int}'), ('y_block', '$y{int}'), ('value', '@image')],
                                   active_scroll='wheel_zoom',
                                   plot_width=300,
                                   plot_height=300,
                                   x_range=x_range,
                                   y_range=y_range)
            plot.x_range.range_padding = 0
            plot.y_range.range_padding = 0

            data_dim = np.flipud(data[0, 0, :, :, idx])
            plot.image(image=[data_dim], y=0, x=0, dh=data_dim.shape[1], dw=data_dim.shape[0], palette='Viridis256')
            plot.grid.grid_line_width = 0

            x_range, y_range = plot.x_range, plot.y_range
            plots.append(plot)

        plots = layouts.gridplot([plots], toolbar_location=None)
        script, div = embed.components(plots)

    return render_template('register_qa.html', key=key, path=path, script=script, div=div)


@pipeline_bp.route('/register_viz/<string:key>', methods=['GET'])
def register_viz(key):
    key = decode(key)
    try:
        link = (models.RegisterVizLink & key).fetch1('register_viz_link')
    except dj.DataJointError as err:
        return 'Link not available: %s\n%s' % (key, err), 500
    return redirect(link)


@pipeline_bp.route('/segment_viz/<string:key>', methods=['GET'])
def segment_viz(key):
    key = decode(key)
    try:
        link = (models.SegmentVizLink & key).fetch1('segment_viz_link')
    except dj.DataJointError as err:
        return 'Link not available: %s\n%s' % (key, err), 500
    return redirect(link)
