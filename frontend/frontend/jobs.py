"""Endpoints related to pipeline jobs."""

from flask import Blueprint, render_template, request
from flask_wtf import FlaskForm
from wtforms import SelectField

import starmap_api

JOBS_BP = Blueprint('jobs', __name__)


class RemoveJobsForm(FlaskForm):
    """Empty form for jobs."""
    reservation_filter = SelectField('Job Reservations to Remove',
                                     choices=[('errors', 'Reservations with Errors'), ('all', 'All Reservations')])


@JOBS_BP.route('/', methods=['GET', 'POST'])
def jobs():
    """Endpoint for viewing and adding information on image collections."""
    form = RemoveJobsForm()
    if request.method == 'POST':
        starmap_api.jobs_remove(form.reservation_filter.data)

    job_list = starmap_api.jobs_list()
    return render_template('jobs_list.html', form=form, jobs=job_list)
