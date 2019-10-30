"""Endpoints related to pipeline jobs."""

from flask import Blueprint, render_template, request
from flask_wtf import FlaskForm

from starmap.datajoint.pipeline_thick import SCHEMA


JOBS_BLUEPRINT = Blueprint('jobs', __name__)

class RemoveErrorsForm(FlaskForm):
    """Empty form for deleting all jobs."""


@JOBS_BLUEPRINT.route('/', methods=['GET', 'POST'])
def jobs():
    """Endpoint for viewing and adding information on image collections."""
    form = RemoveErrorsForm()
    if request.method == 'POST':
        (SCHEMA.jobs & {'status': 'error'}).delete()

    job_list = SCHEMA.jobs.fetch(as_dict=True)
    return render_template('jobs_list.html', form=form, jobs=job_list)
