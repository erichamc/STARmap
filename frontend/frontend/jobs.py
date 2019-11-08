"""Endpoints related to pipeline jobs."""

from flask import Blueprint, render_template, request
from flask_wtf import FlaskForm
from wtforms import SelectField

from starmap.datajoint.pipeline_thick import SCHEMA


JOBS_BP = Blueprint('jobs', __name__)

class RemoveJobsForm(FlaskForm):
    """Empty form for jobs."""
    job_type = SelectField('Job Reservations to Remove',
                           choices=[('errors', 'Reservations with Errors'),
                                    ('all', 'All Reservations')])


@JOBS_BP.route('/', methods=['GET', 'POST'])
def jobs():
    """Endpoint for viewing and adding information on image collections."""
    form = RemoveJobsForm()
    if request.method == 'POST':
        query = SCHEMA.jobs
        if form.job_filter.data == 'errors':
            query &= {'status': 'error'}
        query.delete()

    job_list = SCHEMA.jobs.fetch(as_dict=True)
    return render_template('jobs_list.html', form=form, jobs=job_list)
