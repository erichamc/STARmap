"""Endpoints related to pipeline jobs."""

from flask import Blueprint, Markup, render_template

import starmap_api

PIPELINE_BP = Blueprint('pipeline', __name__)


@PIPELINE_BP.route('/diagram')
def diagram():
    """Endpoint for displaying the DAG of the pipeline."""
    pipeline_diagram = starmap_api.erd_get()
    dot = pipeline_diagram.make_dot()

    # Because they confuse the diagram and are not very useful, remove
    # Processing node and any edges connected to it.
    to_remove = []
    for edge in dot.get_edges():
        if (edge.get_source() in ['Processing', 'ProcessingParams']
                or edge.get_destination() in ['Processing', 'ProcessingParams']):
            to_remove.append((edge.get_source(), edge.get_destination()))

    for src, dst in to_remove:
        dot.del_edge(src, dst)

    dot.del_node('Processing')
    dot.del_node('ProcessingParams')

    svg = dot.create_svg().decode('utf-8')
    return render_template('pipeline_diagram.html', svg=Markup(svg))
