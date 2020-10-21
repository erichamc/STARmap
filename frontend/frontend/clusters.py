"""Endpoints for managing dask clusters."""
import os

import datajoint as dj
from flask import Blueprint, render_template
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb

# pylint: disable=no-member  # The dj virtual module and flask form have many runtime classes.

dj.config['enable_python_native_blobs'] = True
models = dj.create_virtual_module('shared_models.py', os.environ['STARMAP_DB_PREFIX'] + '_shared')

clusters_bp = Blueprint('clusters', __name__)
default_breadcrumb_root(clusters_bp, '.clusters')


@clusters_bp.route('/')
@register_breadcrumb(clusters_bp, '.', 'Dask Clusters')
def cluster_list():
    """View state of dask clusters."""
    clusters = models.DaskClusters.fetch(as_dict=True)
    # TODO: Avoid hard-coding this:
    dask_proxy = 'https://jhub.starmap.dlab.science/services/dask-gateway'
    return render_template('cluster_list.html', dask_proxy=dask_proxy, clusters=clusters)
