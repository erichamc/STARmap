"""Endpoints related to pipeline jobs."""

import datajoint as dj
from flask import Blueprint, Markup, render_template

from starmap.datajoint.pipeline_thick import SCHEMA


PIPELINE_BP = Blueprint('pipeline', __name__)

@PIPELINE_BP.route('/diagram')
def diagram():
    """Endpoint for displaying the DAG of the pipeline."""
    pipeline_diagram = dj.ERD(SCHEMA)
    svg = pipeline_diagram.make_dot().create_svg().decode('utf-8')
    return render_template('pipeline_diagram.html', svg=Markup(svg))
