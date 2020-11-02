"""Endpoints related to images."""
import collections
import os

from bokeh import embed, layouts, plotting
import datajoint as dj
from flask import Blueprint, Markup, redirect, render_template
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb
import numpy as np

import shared_forms
import shared_pipeline
import thick_forms

import frontend_io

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
    'register_calc_stain': {
        'form': thick_forms.RegisterCalcStainForm,
        'params_model': models.RegisterCalcStainParams
    },
    'register_calc_comb': {
        'form': thick_forms.RegisterCalcCombForm,
        'params_model': models.RegisterCalcCombParams
    },
    'register_full': {
        'form': thick_forms.RegisterFullForm,
        'params_model': models.RegisterFullParams
    },
    'register_shift': {
        'form': thick_forms.RegisterShiftForm,
        'params_model': models.RegisterShiftParams
    },
    # 'normalize': {
    #     'form': thick_forms.NormalizeForm,
    #     'params_model': models.NormalizeParams
    # },
    'featurize': {
        'form': thick_forms.FeaturizeForm,
        'params_model': models.FeaturizeParams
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

    reg_key = lambda r: shared_pipeline.encode({**key, 'acquisition_round': r})
    reg_rnds = (models.RegisterRound & key).fetch('acquisition_round')
    reg_rnds = {r: reg_key(r) for r in reg_rnds}

    has_reg_viz = len(models.RegisterVizLink & key)
    has_seg_viz = len(models.SegmentVizLink & key)
    return render_template('thick_processing_get.html',
                           key=key,
                           encoded_key=shared_pipeline.encode(key),
                           has_stitch_viz=has_stitch_viz,
                           reg_rnds=reg_rnds,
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


@thick_bp.route('/register_qa/<string:key>', methods=['GET'])
@register_breadcrumb(thick_bp, '.register_qa', 'Register QA')
def register_qa(key):
    key = shared_pipeline.decode(key)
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

    return render_template('thick_register_qa.html', key=key, path=path, script=script, div=div)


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
