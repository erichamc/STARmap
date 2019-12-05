"""Endpoints related to pipeline parameterization."""

import logging

import prodict  # pylint: disable=syntax-error
from flask import Blueprint, jsonify, redirect, render_template, request
from flask_wtf import FlaskForm
from wtforms import SelectField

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

    entity = starmap_api.nuclei_detection_get(processing_id)
    if entity:
        collection_name = entity['collection_name']

        layer_name = f'{collection_name}-proc{processing_id:03}-smooth'
        layer_path = entity['nuclei_detection_smoothed_data_path']
        layers.append({'name': layer_name, 'path': layer_path, 'shader': cloud_config.Shader.SINGLE_CHANNEL})

        layer_name = f'{collection_name}-proc{processing_id:03}-nucdet'
        layer_path = entity['nuclei_detection_nuclei_mask_path']
        layers.append({'name': layer_name, 'path': layer_path, 'shader': cloud_config.Shader.SINGLE_CHANNEL})

    entity = starmap_api.nuclei_seg_get(processing_id)
    if entity:
        collection_name = entity['collection_name']
        layer_name = f'{collection_name}-proc{processing_id:03}-nucseg'
        layer_path = entity['nuclei_segmentation_path']
        layers.append({'name': layer_name, 'path': layer_path, 'shader': cloud_config.Shader.COLORMAP_JET})

    entity = starmap_api.cellbody_seg_get(processing_id)
    if entity:
        collection_name = entity['collection_name']
        layer_name = f'{collection_name}-proc{processing_id:03}-cellbodyseg'
        layer_path = entity['cell_body_segmentation_path']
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
        layer_path = entity['cell_body_segmentation_analysis_viz_path']
        layers.append({'name': layer_name, 'path': layer_path, 'shader': cloud_config.Shader.MULTI_CHANNEL})

    viewer_ip = starmap_api.env_param_get('viewer_ip')
    payload = cloud_config.create_payload(layers)
    url = '%s/#!%s' % (viewer_ip, payload)
    return redirect(url)


class ProcessingForm(FlaskForm):
    """Form used for creating a new processing parameterizations."""
    collection_name = SelectField('Image Collection To Process')
    processing_params_name = SelectField('Processing Params')


@PROCESSING_BP.route('', methods=['GET', 'POST'])
def processing():
    """Endpoint for showing processing details."""
    form = ProcessingForm()
    form.collection_name.choices = [(c['collection_name'], c['collection_name']) for c in starmap_api.collection_list()]
    form.processing_params_name.choices = [(c['processing_params_name'], c['processing_params_name'])
                                           for c in starmap_api.processing_params_list()]

    if request.method == 'POST':
        if not form.validate_on_submit():
            logging.error('ProcessingForm errors: %s', form.errors)
            return jsonify(errors=form.errors), 400
        data = prodict.Prodict()
        form.populate_obj(data)
        starmap_api.processing_insert(data)

    processing_list = starmap_api.processing_list()
    return render_template('processing_list.html', processings=processing_list, form=form)
