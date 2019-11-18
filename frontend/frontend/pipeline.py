"""Endpoints related to pipeline jobs."""

from flask import Blueprint, Markup, render_template

import starmap_api

PIPELINE_BP = Blueprint('pipeline', __name__)


@PIPELINE_BP.route('/diagram')
def diagram():
    """Endpoint for displaying the DAG of the pipeline."""
    pipeline_diagram = starmap_api.erd_get()

    svg = pipeline_diagram.make_dot().create_svg().decode('utf-8')
    return render_template('pipeline_diagram.html', svg=Markup(svg))
