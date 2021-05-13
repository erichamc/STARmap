"""Endpoints related to pipeline parameterization."""
import base64
import collections
import hashlib
import logging
import os
import pickle
import re
import urllib.parse
import zlib

import datajoint as dj
import numpy as np
import stringcase
from bokeh import embed, layouts
from bokeh import models as bokeh_models
from bokeh import plotting
from flask import (
    abort,
    Blueprint,
    Markup,
    flash,
    json,
    jsonify,
    redirect,
    render_template,
    request,
    session,
)
from flask.helpers import send_from_directory
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb
from wtforms import SelectField
import xarray as xr

from app.core import forms
from app.core import frontend_io


class PipelineError(Exception):
    """Error in frontend pipeline processing."""


# TODO: Avoid hard-coding this:
DASK_GATEWAY = "https://jhub.starmap.dlab.science/services/dask-gateway"

logger = logging.getLogger(__name__)

# pylint: disable=no-member  # The dj virtual module and flask form have many runtime classes.

dj.config["enable_python_native_blobs"] = True
models = dj.create_virtual_module(
    "pipeline.py", os.environ["STARMAP_DB_PREFIX"] + "_starmap"
)

pipeline_bp = Blueprint("pipeline", __name__)
default_breadcrumb_root(pipeline_bp, ".")

config_dct = collections.OrderedDict(
    {
        "tiff_stack": {
            "form": forms.TiffStackForm,
            "params_model": models.TiffStackParams,
        },
        "preprocess": {
            "form": forms.PreprocessForm,
            "params_model": models.PreprocessParams,
        },
        "stitch": {"form": forms.StitchForm, "params_model": models.StitchParams},
        "register_stain": {
            "form": forms.RegisterStainForm,
            "params_model": models.RegisterStainParams,
        },
        "register_comb": {
            "form": forms.RegisterCombForm,
            "params_model": models.RegisterCombParams,
        },
        "register_full": {
            "form": forms.RegisterFullForm,
            "params_model": models.RegisterFullParams,
        },
        "featurize_sparse": {
            "form": forms.FeaturizeSparseForm,
            "params_model": models.FeaturizeSparseParams,
        },
        "normalize": {
            "form": forms.NormalizeForm,
            "params_model": models.NormalizeParams,
        },
        "featurize": {
            "form": forms.FeaturizeForm,
            "params_model": models.FeaturizeParams,
        },
        "nucleus_segment": {
            "form": forms.NucleusSegmentForm,
            "params_model": models.NucleusSegmentParams,
        },
        "cell_segment": {
            "form": forms.CellSegmentForm,
            "params_model": models.CellSegmentParams,
        },
        "cell_expand": {
            "form": forms.CellExpandForm,
            "params_model": models.CellExpandParams,
        },
        "analyze_carry_over": {
            "form": forms.AnalyzeCarryOverForm,
            "params_model": models.AnalyzeCarryOverParams,
        },
        "analyze": {
            "form": forms.AnalyzeForm,
            "params_model": models.AnalyzeParams,
        },
        "correct_carry_over": {
            "form": forms.CorrectCarryOverForm,
            "params_model": models.CorrectCarryOverParams,
        },
    }
)

acq_bc = lambda: [{"text": "%(acquisition_name)s" % request.view_args}]
spec_bc = lambda: [{"text": "%(specification_params_name)s" % request.view_args}]
proc_bc = lambda: [
    {"text": "%(acquisition_name)s-%(specification_params_name)s" % request.view_args}
]


def plist_bc():
    params_type = request.view_args["params_type"]
    params_type = stringcase.titlecase(params_type)
    return [{"text": "%s Params" % params_type}]


def pget_bc():
    params_type = request.view_args["params_type"]
    params_type_title = stringcase.titlecase(params_type)
    name = urllib.parse.unquote_plus(request.view_args["name"])
    return [
        {"text": "%s Params" % params_type_title, "url": "../" + params_type},
        {"text": name},
    ]


def encode(key_encoded):
    return base64.urlsafe_b64encode(zlib.compress(pickle.dumps(key_encoded)))


def decode(key):
    return pickle.loads(zlib.decompress(base64.urlsafe_b64decode(key)))


def create_prefix_form():
    rounds = (
        models.Acquisition.AcquisitionRound() - models.AcquisitionRoundPrefix()
    ).fetch("acquisition_round")
    rounds = rounds.tolist()
    if rounds:
        form = forms.AcquisitionRoundPrefixForm()
        form.acquisition_round.choices = rounds
        return form
    return None


@pipeline_bp.route("/static/<path:path>")
def send_static(path):
    return send_from_directory("static", path)


@pipeline_bp.route("/")
@register_breadcrumb(pipeline_bp, ".", "StarMap")
def index():
    """Endpoint for basic landing page."""
    if "next_url" in session:
        redirect(session["next_url"])
    return render_template("index.html")


def cid2link(cluster_id):
    return f"{DASK_GATEWAY}/clusters/{cluster_id}/status"


@pipeline_bp.route("/jobs_list", methods=["GET", "POST"])
@register_breadcrumb(pipeline_bp, ".jobs_list", "Jobs")
def job_list():
    form = forms.JobForm()
    if request.method == "POST":
        if form.all_jobs.data:
            models.schema.jobs.delete()
            flash("All jobs deleted", category="success")
        else:
            (models.schema.jobs & {"status": "error"}).delete()
            flash("Error jobs deleted", category="success")
    clusters = models.DaskClusterId.fetch(as_dict=True, order_by="cluster_name")
    cmap = {c["cluster_name"]: cid2link(c["cluster_id"]) for c in clusters}

    jobs = models.schema.jobs.fetch(as_dict=True, order_by="timestamp desc")
    for j in jobs:
        host = j["host"]
        match = re.match(r"^starchart-runner-(?P<name>.*)-\w+-\w+$", host)
        if match:
            name = match.group("name")
            j["cluster_name"] = name
            j["cluster_link"] = cmap.get(name)
        else:
            j["cluster_name"] = None
            j["cluster_link"] = None

    return render_template("job_list.html", jobs=jobs, form=form)


@pipeline_bp.route("/dask_clusters")
@register_breadcrumb(pipeline_bp, ".clusters", "Dask Clusters")
def cluster_list():
    """View state of dask clusters."""
    api_token = os.environ.get("JUPYTERHUB_API_TOKEN")
    if not api_token:
        abort(403)

    hash_object = hashlib.md5(api_token.encode("utf-8"))
    api_token_hash = hash_object.hexdigest()
    clusters = (models.DaskClusterId & {"api_token_hash": api_token_hash}).fetch(
        as_dict=True, order_by="cluster_name"
    )
    for cluster in clusters:
        cluster["cluster_link"] = cid2link(cluster["cluster_id"])
    return render_template("cluster_list.html", clusters=clusters)


@pipeline_bp.route("/params", methods=["GET"])
@register_breadcrumb(pipeline_bp, ".params_sets", "Parameter Sets")
def pipeline():
    params_types = config_dct.keys()
    return render_template("params_sets.html", params_types=params_types)


@pipeline_bp.route("/diagram")
@register_breadcrumb(pipeline_bp, ".diagram", "Diagram")
def pipeline_diagram():
    """Endpoint for displaying the DAG of the pipeline."""
    diagram = dj.Diagram(models)
    if "params" not in request.args:
        diagram.nodes_to_show = {
            n for n in diagram.nodes_to_show if not n.endswith("_params`")
        }
    svg = diagram.make_dot().create_svg().decode("utf-8")
    return render_template("pipeline_diagram.html", svg=Markup(svg))


@pipeline_bp.route("/acquisition_list", methods=["GET", "POST"])
@register_breadcrumb(pipeline_bp, ".acquisition_list", "Acquisitions")
def acquisition_list():
    """Endpoint for viewing and adding information on image collections."""
    form = forms.AcquisitionForm()
    if request.method == "POST":
        if not form.validate_on_submit():
            logger.error("Form input errors: %s", form.errors)
            return jsonify(errors=form.errors), 400

        data = {
            "acquisition_name": form.acquisition_name.data,
            "acquisition_done_file": form.acquisition_done_file.data,
        }

        try:
            models.AcquisitionDoneFile.insert1(data)
        except dj.errors.DuplicateError as err:
            msg = "Error! Attempted to insert duplicate acquisition: %s" % err
            logger.error(msg)
            return jsonify(msg), 400

        flash(
            f'Created new acquisition "{form.acquisition_name.data}"',
            category="success",
        )

    # DataJoint does not have a left join, but this should be equivalent.
    # When the union supports secondary attributes, this can be done via two restrictions.
    query = models.Acquisition * models.Acquisition.aggr(
        models.Acquisition.AcquisitionRound, num_rounds="count(1)"
    )
    acqs = query.fetch(as_dict=True)
    acqs = {acq["acquisition_name"]: acq for acq in acqs}

    acq_infos = models.AcquisitionDoneFile.fetch(
        as_dict=True, order_by="acquisition_name"
    )
    for acq_info in acq_infos:
        acq_info.update(acqs.get(acq_info["acquisition_name"], {}))

    return render_template(
        "acquisition_list.html", acquisition_infos=acq_infos, form=form
    )


@pipeline_bp.route(
    "/acquisition_get/<string:acquisition_name>", methods=["GET", "POST"]
)
@register_breadcrumb(
    pipeline_bp,
    ".acquisition_list.acquisition_get",
    "",
    dynamic_list_constructor=acq_bc,
)
def acquisition_get(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    restrict = {"acquisition_name": acquisition_name}

    form = create_prefix_form()

    if request.method == "POST":
        if not form.validate_on_submit():
            logger.error("Form input errors: %s", form.errors)
            return jsonify(errors=form.errors), 400

        data = {
            "acquisition_name": acquisition_name,
            "acquisition_round": form.acquisition_round.data,
            "acquisition_round_prefix": form.acquisition_round_prefix.data,
        }
        try:
            models.AcquisitionRoundPrefix.insert1(data)
        except dj.errors.DuplicateError as err:
            msg = "Error! Attempted to insert duplicate acquisition round: %s" % err
            logger.error(msg)
            return jsonify(msg), 400

        flash(
            f'Created new acquisition round {form.acquisition_round.data} with prefix "{form.acquisition_round_prefix.data}"',
            category="success",
        )

    # Recreate form, as POST may have changed rounds choices.
    form = create_prefix_form()

    acq_info = (models.AcquisitionDoneFile & restrict).fetch1()
    acq = (models.Acquisition & restrict).fetch(as_dict=True)
    if acq:
        acq_info["acquisition"] = acq[0]
        acq_info["prefixes"] = (
            models.Acquisition * models.AcquisitionRoundPrefix & restrict
        ).fetch(as_dict=True)
        query = (
            models.Acquisition
            * models.Acquisition.AcquisitionRound
            * models.Acquisition.AcquisitionChannel
        )
        acq_info["channels"] = (query & restrict).fetch(as_dict=True)

    processings = ((models.Processing * models.Specification) & restrict).fetch(
        as_dict=True
    )
    return render_template(
        "acquisition_get.html",
        form=form,
        acquisition_info=acq_info,
        processings=processings,
    )


@pipeline_bp.route("/params/<string:params_type>", methods=["GET", "POST"])
@register_breadcrumb(
    pipeline_bp, ".params_sets.params", "", dynamic_list_constructor=plist_bc
)
def params_list(params_type):
    config = config_dct[params_type]
    form = config["form"]()
    model = config["params_model"]
    params_name = f"{params_type}_params_name"
    params_title = stringcase.titlecase(model.table_name)

    if request.method == "POST":
        if not form.validate_on_submit():
            logger.error("Error creating %s: %s", params_title, str(form.errors))

            error_dct = {
                form[name].label.text: " ".join(msgs)
                for name, msgs in form.errors.items()
            }

            errors = [f"Error! {params_title} not created."]
            errors.extend([f"{k}: {v}" for k, v in error_dct.items()])
            flash("<br/>".join(errors), category="danger")
        else:
            row = {k: v for k, v in form.data.items() if k != "csrf_token"}
            try:
                model.insert1(row)
            except dj.errors.DuplicateError:
                msg = f"Error! {params_title} not created. Attempted to use duplicate name: {form[params_name].data}"
                logger.error(msg)
                flash(msg, category="danger")
            else:
                flash(
                    f'Created new {params_title} "{form[params_name].data}"',
                    category="success",
                )

    pnames = list(model.heading.attributes.keys())
    plist = model.fetch(as_dict=True, order_by=params_name)
    return render_template(
        "params_list.html",
        params_type=params_type,
        header=pnames,
        params_list=plist,
        form=form,
    )


@pipeline_bp.route("/params/<string:params_type>/<string:name>", methods=["GET"])
@register_breadcrumb(
    pipeline_bp, ".params_sets.params_get", "", dynamic_list_constructor=pget_bc
)
def params_get(params_type, name):
    model = config_dct[params_type]["params_model"]
    name = urllib.parse.unquote_plus(name)
    params_name = f"{params_type}_params_name"
    params = (model & {params_name: name}).fetch1()
    return render_template(
        "params_get.html", params_type=params_type, name=name, params=params
    )


@pipeline_bp.route("/specification_list", methods=["GET", "POST"])
@register_breadcrumb(pipeline_bp, ".specification_list", "Specifications")
def specification_list():
    form = forms.SpecificationForm
    has_params = False

    for data in config_dct.values():
        model = data["params_model"]
        # TODO: Is there anyway to do this as a single query and avoid all these queries?
        primary_kvs = model.fetch("KEY")

        if primary_kvs:
            has_params = True
            key_val = primary_kvs[0]
            assert (
                len(key_val) == 1
            ), "Params table %s has more than one key field %s" % (
                model.table_name,
                key_val,
            )
            field_name = list(key_val.keys())[0]

            choices = [(None, "None")]
            for key_val in primary_kvs:
                val = list(key_val.values())[0]
                choices.append((val, val))
            field = SelectField(field_name, choices=choices)
            setattr(form, field_name, field)

    if has_params:
        form = form()
    else:
        form = None

    if request.method == "POST":
        if not form.validate_on_submit():  # pylint: disable=no-value-for-parameter
            logger.error("Error creating specification %s", str(form.errors))

            error_dct = {
                form[name].label.text: " ".join(msgs)
                for name, msgs in form.errors.items()
            }

            errors = ["Error! Specification not created."]
            errors.extend([f"{k}: {v}" for k, v in error_dct.items()])
            flash("<br/>".join(errors), category="danger")
        else:
            # None option gets converted to string?!
            row = {
                k: v for k, v in form.data.items() if k != "csrf_token" and v != "None"
            }
            try:
                models.Specification.insert1(row)
            except dj.errors.DuplicateError:
                msg = f"Error! Specification not created. Attempted to use duplicate name: {form.specification_params_name.data}"
                logger.error(msg)
                flash(msg, category="danger")
            else:
                flash(
                    f'Created new specification "{form.specification_params_name.data}"',
                    category="success",
                )

    header = list(models.Specification.heading.attributes.keys())
    spec_list = models.Specification.fetch(as_dict=True)
    return render_template(
        "specification_list.html", form=form, header=header, spec_list=spec_list
    )


@pipeline_bp.route(
    "/specification_get/<string:specification_params_name>", methods=["GET"]
)
@register_breadcrumb(
    pipeline_bp,
    ".specification_list.specification_get",
    "",
    dynamic_list_constructor=spec_bc,
)
def specification_get(specification_params_name):
    spec = (
        models.Specification & {"specification_params_name": specification_params_name}
    ).fetch1()
    spec_dct = {name: value for name, value in spec.items() if value is not None}
    params = {}
    for config in config_dct.values():
        model = config["params_model"]
        name = list(model.heading.attributes.keys())[0]
        if name in spec_dct:
            params[name] = (model & spec_dct).fetch1()
        else:
            params[name] = {}
    return render_template(
        "specification_get.html",
        specification_params_name=specification_params_name,
        params=params,
    )


@pipeline_bp.route("/processing_list", methods=["GET", "POST"])
@register_breadcrumb(pipeline_bp, ".processing_list", "Processings")
def processing_list():
    acq_choices = [k["acquisition_name"] for k in models.Acquisition.fetch("KEY")]
    spec_choices = [
        k["specification_params_name"] for k in models.Specification.fetch("KEY")
    ]

    if acq_choices and spec_choices:
        form = forms.ProcessingForm()
        form.acquisition_name.choices = acq_choices
        form.specification_params_name.choices = spec_choices
    else:
        form = None

    if request.method == "POST":
        if not form.validate_on_submit():
            logger.error("Error creating processing %s", str(form.errors))
            error_dct = {
                form[name].label.text: " ".join(msgs)
                for name, msgs in form.errors.items()
            }
            errors = ["Error! Processing not created."]
            errors.extend([f"{k}: {v}" for k, v in error_dct.items()])
            flash("<br/>".join(errors), category="danger")
        else:
            row = {k: v for k, v in form.data.items() if k != "csrf_token"}
            try:
                models.Processing.insert1(row)
            except dj.errors.DuplicateError:
                msg = "Error! Processing not created -- it was a duplicate"
                logger.error(msg)
                flash(msg, category="danger")
            else:
                flash(
                    f'Created new processing "{form.acquisition_name.data}" - "{form.specification_params_name.data}',
                    category="success",
                )

    proc_list = models.Processing.fetch(as_dict=True, order_by="acquisition_name")
    return render_template("processing_list.html", form=form, proc_list=proc_list)


@pipeline_bp.route(
    "/processing_get/<string:acquisition_name>/<string:specification_params_name>",
    methods=["GET"],
)
@register_breadcrumb(
    pipeline_bp, ".processing_list.processing_get", "", dynamic_list_constructor=proc_bc
)
def processing_get(acquisition_name, specification_params_name):
    restrict = {
        "acquisition_name": acquisition_name,
        "specification_params_name": specification_params_name,
    }
    key = ((models.Specification * models.Processing) & restrict).fetch1()
    key = {name: value for name, value in key.items() if value is not None}

    has_stitch_viz = len(models.StitchViz & key)

    reg_key = lambda r: encode({**key, "acquisition_round": r})
    reg_rnds = (models.RegisterFullRound & key).fetch("acquisition_round")
    reg_rnds = {r: reg_key(r) for r in reg_rnds}

    stitch_tiffs = (models.StitchRoundConvert & key).fetch(
        "acquisition_round",
        "stitch_round_convert_tiff_path",
        order_by="acquisition_round",
    )
    stitch_tiffs = zip(*stitch_tiffs)
    reg_tiffs = (models.RegisterFullRound & key).fetch(
        "acquisition_round",
        "register_full_round_tiff_path",
        order_by="acquisition_round",
    )
    reg_tiffs = zip(*reg_tiffs)

    stitch_viz_rnds = (models.StitchRoundViz & key).fetch("acquisition_round")
    reg_viz_rnds = (models.RegisterFullRoundViz & key).fetch("acquisition_round")
    has_reg_viz = len(models.RegisterViz & key)

    has_norm_viz = len(models.NormalizeViz & key)
    has_seg_viz = len(models.SegmentViz & key)
    return render_template(
        "processing_get.html",
        key=key,
        encoded_key=encode(key),
        stitch_tiffs=stitch_tiffs,
        stitch_viz_rnds=stitch_viz_rnds,
        has_stitch_viz=has_stitch_viz,
        reg_rnds=reg_rnds,
        reg_tiffs=reg_tiffs,
        reg_viz_rnds=reg_viz_rnds,
        has_reg_viz=has_reg_viz,
        has_norm_viz=has_norm_viz,
        has_seg_viz=has_seg_viz,
    )


@pipeline_bp.route(
    "/stitch_round_viz/<string:key>/<int:rnd>/<string:kind>", methods=["GET"]
)
def stitch_round_viz(key, rnd, kind):
    key = decode(key)
    key["acquisition_round"] = rnd

    # if kind == 'tiff':
    #     tiff_path = (models.StitchRoundConvert & key).fetch1('stitch_round_convert_tiff_path')
    #     return tiff_redirect(tiff_path)

    if kind == "3d":
        column = "stitch_round_viz_payload"
    elif kind == "zmax":
        column = "stitch_round_viz_z_payload"
    else:
        abort(400)

    try:
        payload = (models.StitchRoundViz & key).fetch1(column)
    except dj.DataJointError as err:
        return "Link not available: %s\n%s" % (key, err), 500
    return viewer_redirect(payload)


@pipeline_bp.route("/stitch_viz/<string:key>", methods=["GET"])
def stitch_viz(key):
    key = decode(key)
    try:
        payload = (models.StitchViz & key).fetch1("stitch_viz_payload")
    except dj.DataJointError as err:
        return "Link not available: %s\n%s" % (key, err), 500
    return viewer_redirect(payload)


@pipeline_bp.route("/raw_data_qa/<string:key>", methods=["GET"])
@register_breadcrumb(pipeline_bp, ".raw_data_qa", "Raw Data QA")
def raw_data_qa(key):
    key = decode(key)
    rnds, fovs, dcts = (models.RawDataQaRound.Fov & key).fetch(
        "acquisition_round",
        "raw_data_qa_round_fov_num",
        "raw_data_qa_round_fov",
        order_by="acquisition_round",
    )

    script, div = None, None
    x_range, y_range = None, None

    plots = []
    for rnd, fov, dct in zip(rnds, fovs, dcts):
        arr = xr.DataArray.from_dict(dct).compute()

        plots_chn = []
        for arr_chn in arr:
            data = np.flipud(arr_chn.data)

            chn = arr_chn["channel"].item()
            plot = plotting.figure(
                title=f"FOV {fov} Round {rnd} Channel {chn}",
                tooltips=[("x", "$x{int}"), ("y", "$y{int}"), ("value", "@image{0.1}")],
                active_scroll="wheel_zoom",
                match_aspect=True,
                plot_height=500,
                plot_width=500,
                x_range=x_range,
                y_range=y_range,
                x_axis_label="x",
                y_axis_label="y",
            )

            plot.x_range.range_padding = 0
            plot.y_range.range_padding = 0

            plot.image(image=[data], y=0, x=0, dh=data.shape[0], dw=data.shape[1])
            plot.grid.grid_line_width = 0

            x_range, y_range = plot.x_range, plot.y_range
            plots_chn.append(plot)
        plots.append(plots_chn)

    plots = layouts.gridplot(plots)
    script, div = embed.components(plots)

    return render_template("raw_data_qa.html", key=key, script=script, div=div)


@pipeline_bp.route("/register_qa/<string:key>", methods=["GET"])
@register_breadcrumb(pipeline_bp, ".register_qa", "Register QA")
def register_qa(key):
    key = decode(key)
    try:
        data_dict = (models.RegisterFullRound & key).fetch1(
            "register_full_round_shifts"
        )
    except dj.DataJointError as err:
        return "Register qa not available: %s\n%s" % (key, err), 500

    data = xr.DataArray.from_dict(data_dict)
    assert len(data["z_chunk"]) == 1
    assert len(data["shift"]) == 3

    data = data.compute()
    plots = []
    x_range, y_range = None, None

    for data_chn in data:
        chn = data_chn["channel"].item()
        plots_chn = []
        for idx, dim in enumerate(["z", "y", "x"]):
            data_dim = np.flipud(data_chn.sel(z_chunk=0, shift=idx))
            plot = plotting.figure(
                title=f"Channel {chn} {dim}-shifts",
                tooltips=[
                    ("x_block", "$x{int}"),
                    ("y_block", "$y{int}"),
                    ("value", "@image{0.1}"),
                ],
                active_scroll="wheel_zoom",
                match_aspect=True,
                x_range=x_range,
                y_range=y_range,
                x_axis_label="x-block",
                y_axis_label="y-block",
            )

            color_mapper = bokeh_models.LinearColorMapper(
                palette="Viridis256", low=data_dim.min(), high=data_dim.max()
            )
            color_bar = bokeh_models.ColorBar(
                color_mapper=color_mapper,
                ticker=bokeh_models.BasicTicker(),
                location=(0, 0),
            )
            plot.add_layout(color_bar, "right")

            plot.x_range.range_padding = 0
            plot.y_range.range_padding = 0

            plot.image(
                image=[data_dim],
                y=0,
                x=0,
                dh=data_dim.shape[0],
                dw=data_dim.shape[1],
                palette="Viridis256",
            )
            plot.grid.grid_line_width = 0

            x_range, y_range = plot.x_range, plot.y_range
            plots_chn.append(plot)
        plots.append(plots_chn)

    plots = layouts.gridplot(plots)
    script, div = embed.components(plots)

    return render_template("register_qa.html", key=key, script=script, div=div)


@pipeline_bp.route(
    "/register_round_viz/<string:key>/<int:rnd>/<string:kind>", methods=["GET"]
)
def register_round_viz(key, rnd, kind):
    key = decode(key)
    key["acquisition_round"] = rnd

    # if kind == 'tiff':
    #     tiff_path = (models.RegisterFullRound & key).fetch1('register_full_round_tiff_path')
    #     return tiff_redirect(tiff_path)

    if kind == "3d":
        column = "register_full_round_viz_payload"
    elif kind == "zmax":
        column = "register_full_round_viz_z_payload"
    else:
        abort(400)

    try:
        payload = (models.RegisterFullRoundViz & key).fetch1(column)
    except dj.DataJointError as err:
        return "Link not available: %s\n%s" % (key, err), 500
    return viewer_redirect(payload)


@pipeline_bp.route("/register_viz/<string:key>/<string:kind>", methods=["GET"])
def register_viz(key, kind):
    if kind == "3d":
        column = "register_viz_payload"
    elif kind == "zmax":
        column = "register_viz_z_payload"
    else:
        abort(400)
    key = decode(key)
    try:
        payload = (models.RegisterViz & key).fetch1(column)
    except dj.DataJointError as err:
        return "Link not available: %s\n%s" % (key, err), 500
    return viewer_redirect(payload)


@pipeline_bp.route("/normalize_viz/<string:key>/<string:kind>", methods=["GET"])
def normalize_viz(key, kind):
    if kind == "3d":
        column = "normalize_viz_payload"
    elif kind == "zmax":
        column = "normalize_viz_z_payload"
    else:
        abort(400)
    key = decode(key)
    try:
        payload = (models.NormalizeViz & key).fetch1(column)
    except dj.DataJointError as err:
        return "Link not available: %s\n%s" % (key, err), 500
    return viewer_redirect(payload)


@pipeline_bp.route("/segment_viz/<string:key>/<string:kind>", methods=["GET"])
def segment_viz(key, kind):
    if kind == "3d":
        column = "segment_viz_payload"
    elif kind == "zmax":
        column = "segment_viz_z_payload"
    else:
        abort(400)
    key = decode(key)
    try:
        payload = (models.SegmentViz & key).fetch1(column)
    except dj.DataJointError as err:
        return "Link not available: %s\n%s" % (key, err), 500
    return viewer_redirect(payload)


def viewer_redirect(payload):
    # TODO: Move away from env vars here.
    viewer_url = os.environ["STARMAP_VIEWER"]
    ngauth_server = os.environ.get("STARMAP_NGAUTH_SERVER")
    data_server = os.environ.get("STARMAP_DATA_SERVER")
    data_path = os.environ.get("STARMAP_VIZ_DATA_PATH")

    if data_server:
        if not data_path:
            raise ValueError("Must specify data_path if data_server provided")
        if ngauth_server:
            raise ValueError("Cannot specify both data_server and ngauth_server")

    stage_dct = json.loads(payload)  # neuroglancer.ViewerState as dictionary
    for layer in stage_dct["layers"]:
        for source in layer["source"]:
            # if ngauth_server:
            # TODO: Remove the following line and re-instate the previous line.
            # Temporary hack so that old payloads do not go through the ngauth server.
            if ngauth_server and data_path in source["url"]:
                source["url"] = source["url"].replace(
                    "gs://", f"gs+ngauth+{ngauth_server}/"
                )
            elif data_server:
                source["url"] = source["url"].replace(data_path, data_server)

    payload = urllib.parse.quote(json.dumps(stage_dct))
    return redirect(f"{viewer_url}/#!{payload}")


# def tiff_redirect(tiff_path):
#     data_server = os.environ.get('STARMAP_DATA_SERVER')
#     if data_server:
#         data_path = os.environ['STARMAP_VIZ_DATA_PATH']
#         tiff_path = tiff_path.replace(data_path, data_server)
#     elif frontend_io.is_gcs(tiff_path):
#         tiff_path = 'https://storage.googleapis.com/' + tiff_path[5:]
#     return redirect(tiff_path)
