"""Endpoints related to pipeline parameterization."""
import base64
import collections
import hashlib
import json
import logging
import os
import pickle
import re
import urllib.parse
import zlib

import datajoint as dj
import kubernetes
import numpy as np
import pandas as pd
import stringcase
from app.core import forms, visualization
from bokeh import embed, layouts
from bokeh import models as bokeh_models
from bokeh import plotting
from flask import (
    Blueprint,
    Markup,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask.helpers import send_from_directory
from flask_breadcrumbs import default_breadcrumb_root, register_breadcrumb
from neuroglancer import url_state
from wtforms import SelectField


class PipelineError(Exception):
    """Error in frontend pipeline processing."""


dj.config["stores"] = {
    "processing": {
        "protocol": "fsspec",
        "location": os.environ["PROCESSING_PATH"] + "/data",
    },
    "visualization": {
        "protocol": "fsspec",
        "location": os.environ["VISUALIZATION_PATH"] + "/data",
    },
}

logger = logging.getLogger(__name__)

models = dj.create_virtual_module("pipeline.py", os.environ["STARMAP_DB"])

pipeline_bp = Blueprint("pipeline", __name__)
default_breadcrumb_root(pipeline_bp, ".")

config_dct = collections.OrderedDict(
    {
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


def spec_bc():
    name = request.view_args["specification_params_name"]
    return [{"text": name}]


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
    return render_template("index.html")


def cid2link(cluster_id):
    dask_gateway_services = os.environ["DASK_GATEWAY_SERVICES"]
    return f"{dask_gateway_services}/clusters/{cluster_id}/status"


def cid2workers(cluster_id):
    dask_gateway_services = os.environ["DASK_GATEWAY_SERVICES"]
    return f"{dask_gateway_services}/clusters/{cluster_id}/info/main/workers.html"


@pipeline_bp.route("/jobs", methods=["GET", "POST"])
@register_breadcrumb(pipeline_bp, ".jobs", "Jobs")
def jobs():
    refresh = request.args.get("refresh")

    form = forms.JobForm()
    if request.method == "POST":
        if form.all_jobs.data:
            models.schema.jobs.delete()
            flash("All jobs deleted", category="success")
        else:
            (models.schema.jobs & {"status": "error"}).delete()
            flash("Error jobs deleted", category="success")
    clusters = models.DaskClusterDetails.fetch(as_dict=True)
    cmap = {}
    for cluster in clusters:
        kind = cluster["cluster_kind"]
        name = cluster["cluster_name"]
        host = cluster["hostname"]
        cmap[(host, kind)] = name, cid2link(name)

    jobs = models.schema.jobs.fetch(as_dict=True, order_by="timestamp desc")
    for job in jobs:
        host = job["host"]
        match = re.match(r"^runner-(?P<kind>.*)-\w+-\w+$", host)
        kind = match.group("kind")
        name, cluster_link = cmap.get((host, kind), (None, None))
        job["cluster_kind"] = kind
        job["cluster_hostname"] = host
        job["cluster_name"] = name
        job["cluster_link"] = cluster_link

    return render_template("jobs.html", jobs=jobs, form=form, refresh=refresh)


@pipeline_bp.route("/clusters")
@register_breadcrumb(pipeline_bp, ".clusters", "Dask Clusters")
def clusters():
    """View state of dask clusters."""
    try:
        api_token = os.environ["JUPYTERHUB_API_TOKEN"]
    except KeyError:
        return render_template("not_available_local.html", title="Dask Clusters")

    hash_object = hashlib.md5(api_token.encode("utf-8"))
    api_token_hash = hash_object.hexdigest()
    clusters = (models.DaskClusterDetails & {"api_token_hash": api_token_hash}).fetch(
        as_dict=True, order_by="cluster_kind"
    )
    for cluster in clusters:
        cluster["cluster_link"] = cid2link(cluster["cluster_name"])
    return render_template("clusters.html", clusters=clusters)


@pipeline_bp.route("/pod_killer", methods=["GET", "POST"])
@register_breadcrumb(pipeline_bp, ".pod_killer", "Pod Killer")
def pod_killer():
    try:
        import dask_gateway
    except RuntimeError:
        return render_template("not_available_local.html", title="Pod Killer")

    gateway = dask_gateway.Gateway()
    cluster_names = sorted([c.name for c in gateway.list_clusters()])

    form = forms.PodKillerForm()
    form.cluster_name.choices = cluster_names

    if request.method == "POST":
        cluster_name = form.cluster_name.data
        num_to_kill = form.num_to_kill.data

        # This works on distributed clusters, but not dask-gateway. Instead, use
        # HTML scraping of worker info page.
        # cluster = gateway.connect(cluster_name)
        # workers = cluster.scheduler.workers
        # processing = [(len(state.processing), state.name) for state in workers.values()]
        # sorted_pods = sorted(processing, reverse=True)
        workers_link = cid2workers(cluster_name)
        tables = pd.read_html(workers_link)
        df = tables[0]
        sorted_pods = (
            df[["Processing", "Name"]].sort_values("Processing", ascending=False).values
        )

        if not len(sorted_pods):
            flash(f"No workers found in cluster {cluster_name}", category="danger")
        else:
            kubernetes.config.load_incluster_config()
            namespace = "starmap"
            with kubernetes.client.ApiClient() as api_client:
                k8s_api = kubernetes.client.CoreV1Api(api_client)
                num = 0
                for num_processing, pod_name in sorted_pods[:num_to_kill]:
                    logger.info(
                        "Deleting pod %s with %d processing tasks",
                        pod_name,
                        num_processing,
                    )
                    k8s_api.delete_namespaced_pod(pod_name, namespace)
                    num += 1
            flash(
                f"Killed the {num} most busy pods in cluster {cluster_name}",
                category="success",
            )

    return render_template("pod_killer.html", form=form)


@pipeline_bp.route("/todo", methods=["GET"])
@register_breadcrumb(pipeline_bp, ".todo", "To Do")
def todo():
    table_names = get_sorted_computed_tables(models.schema, models)
    work = []

    join = os.environ.get("DASK_TABLE_JOIN")
    if join:
        join = json.loads(join)
        join = join["join_data"]
        join = {e["table"]: e["kind"] for e in join}
    else:
        join = {}

    processing = getattr(models, "Processing")
    specification = getattr(models, "Specification")

    for order, table_name in enumerate(table_names):
        table = getattr(models, table_name)
        query = (table()._jobs_to_do([]) - table()) & (processing * specification)
        num_jobs = len(query)
        work.append(
            {
                "order": order,
                "table_name": table_name,
                "cluster_kind": join.get(table_name),
                "num_jobs": num_jobs,
            }
        )
    return render_template("todo.html", work=work)


# Not a perfect topological sort.
# Copied from starmap.pipeline.table_metadata
def get_sorted_computed_tables(schema, models):
    return [
        dj.table.lookup_class_name(table, context=models.__dict__)
        for table in dj.Diagram(schema).topological_sort()
        if dj.diagram._get_tier(table) == dj.Computed
    ]


@pipeline_bp.route("/diagram")
@register_breadcrumb(pipeline_bp, ".diagram", "Diagram")
def diagram():
    """Endpoint for displaying the DAG of the pipeline."""
    diagram = dj.Diagram(models)
    if "params" not in request.args:
        diagram.nodes_to_show = {
            n for n in diagram.nodes_to_show if not n.endswith("_params`")
        }
    svg = diagram.make_dot().create_svg().decode("utf-8")
    return render_template("diagram.html", svg=Markup(svg))


@pipeline_bp.route("/acquisition", methods=["GET", "POST"])
@register_breadcrumb(pipeline_bp, ".acquisitions", "Acquisitions")
def acquisitions():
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
    acqs = {a["acquisition_name"]: a for a in acqs}

    query = models.AcquisitionRoundMetadata & {"acquisition_round": 0}
    acqs_md = query.fetch(as_dict=True)
    for a in acqs_md:
        layout = np.array(a["acquisition_round_layout"])
        a["acquisition_round_layout"] = layout
        a["acquisition_round_layout_shape"] = layout.shape
    acqs_md = {a["acquisition_name"]: a for a in acqs_md}

    acq_infos = models.AcquisitionDoneFile.fetch(
        as_dict=True, order_by="acquisition_name"
    )
    for acq_info in acq_infos:
        name = acq_info["acquisition_name"]
        acq_info.update(acqs.get(name, {}))
        acq_info.update(acqs_md.get(name, {}))

    return render_template("acquisitions.html", acquisition_infos=acq_infos, form=form)


def acq_bc(*args, **kwargs):
    name = request.view_args["acquisition_name"]
    url = url_for("pipeline.acquisition", acquisition_name=name)
    return [{"text": name, "url": url}]


@pipeline_bp.route("/acquisition/<string:acquisition_name>", methods=["GET", "POST"])
@register_breadcrumb(
    pipeline_bp,
    ".acquisitions.acquisition",
    "",
    dynamic_list_constructor=acq_bc,
)
def acquisition(acquisition_name):
    """Endpoint for viewing details about a specific image collection."""
    restrict = {"acquisition_name": acquisition_name}

    query = models.Specification - (models.Processing & restrict)
    spec_choices = [
        k["specification_params_name"]
        for k in query.fetch("KEY", order_by="specification_params_name")
    ]

    form = None
    if spec_choices:
        form = forms.ProcessingForm()
        form.specification_params_name.choices = spec_choices

    if request.method == "POST":
        if not form.validate_on_submit():
            logger.error("Form input errors: %s", form.errors)
            return jsonify(errors=form.errors), 400

        data = {
            "acquisition_name": acquisition_name,
            "specification_params_name": form.specification_params_name.data,
        }
        try:
            models.Processing.insert1(data)
        except dj.errors.DuplicateError as err:
            msg = "Error! Attempted to insert duplicate processing: %s" % err
            logger.error(msg)
            return jsonify(msg), 400

        msg = f"Created new processing for spec {form.specification_params_name.data}"
        flash(msg, category="success")

    acq_info = (models.AcquisitionDoneFile & restrict).fetch1()

    acq_md = models.AcquisitionRoundMetadata & restrict
    if len(acq_md):
        acq_md = acq_md.fetch(as_dict=True)[0]
        acq_info.update(acq_md)
        layout = np.array(acq_md["acquisition_round_layout"])
        acq_info["acquisition_round_layout_shape"] = layout.shape

    acq = (models.Acquisition & restrict).fetch(as_dict=True)
    if acq:
        acq_info["acquisition"] = acq[0]
        acq_info["prefixes"] = (
            models.Acquisition * models.AcquisitionRoundPrefix & restrict
        ).fetch(as_dict=True)
        acq_info["num_rounds"] = len(models.Acquisition.AcquisitionRound & restrict)
        query = (
            models.Acquisition
            * models.Acquisition.AcquisitionRound
            * models.Acquisition.AcquisitionChannel
        )
        acq_info["channels"] = (query & restrict).fetch(as_dict=True)

    acqs = (models.Acquisition * models.AcquisitionRoundPrefix & restrict).fetch(
        "acquisition_round", "acquisition_path", "acquisition_round_prefix"
    )
    raw_ims_prefixes = [(rnd, path + "/" + prefix) for rnd, path, prefix in zip(*acqs)]

    raw_tiff_dirs = (models.TiffStackRound & restrict).fetch(
        "acquisition_round", "tiff_stack_round_path", order_by="acquisition_round"
    )
    raw_tiff_dirs = zip(*raw_tiff_dirs)

    raw_qa_keys = (models.RawDataQaRound & restrict).fetch(
        "KEY", order_by="acquisition_round"
    )
    raw_qa_keys = [(k["acquisition_round"], encode(k)) for k in raw_qa_keys]

    processings = models.Processing * models.Specification & restrict
    processings = processings.fetch(
        "acquisition_name",
        "specification_params_name",
        order_by="specification_params_name",
        as_dict=True,
    )
    return render_template(
        "acquisition.html",
        form=form,
        acquisition_info=acq_info,
        processings=processings,
        raw_ims_prefixes=raw_ims_prefixes,
        raw_tiff_dirs=raw_tiff_dirs,
        raw_qa_keys=raw_qa_keys,
    )


@pipeline_bp.route("/paramsets", methods=["GET"])
@register_breadcrumb(pipeline_bp, ".paramsets", "Parameter Sets")
def paramsets():
    params_types = config_dct.keys()
    return render_template("paramsets.html", params_types=params_types)


def pgroup_bc():
    params_type = request.view_args["params_type"]
    params_text = stringcase.titlecase(params_type)
    url = url_for("pipeline.paramsets_group", params_type=params_type)
    return [{"text": params_text, "url": url}]


@pipeline_bp.route("/paramsets/<string:params_type>", methods=["GET", "POST"])
@register_breadcrumb(
    pipeline_bp, ".paramsets.group", "", dynamic_list_constructor=pgroup_bc
)
def paramsets_group(params_type):
    config = config_dct[params_type]
    model = config["params_model"]
    params_name = f"{params_type}_params_name"
    groups = model.fetch(params_name, order_by=params_name).tolist()
    return render_template(
        "paramsets_group.html",
        params_type=params_type,
        groups=groups,
    )


@pipeline_bp.route("/paramsets/<string:params_type>/create", methods=["GET", "POST"])
@register_breadcrumb(pipeline_bp, ".paramsets.group.create", "Create")
def paramsets_group_create(params_type):
    config = config_dct[params_type]
    model = config["params_model"]
    params_name = f"{params_type}_params_name"

    prefill_data = None
    if request.method == "GET":
        prefill_name = request.args.get("prefill")
        if prefill_name:
            prefill_data = (model & {params_name: prefill_name}).fetch1()
            prefill_data[params_name] += " Copy"

    form = config["form"](data=prefill_data)

    if request.method == "POST":
        params_title = stringcase.titlecase(model.table_name)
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
                url = url_for("pipeline.paramsets_group", params_type=params_type)
                return redirect(url)

    return render_template(
        "paramsets_group_create.html",
        params_type=params_type,
        form=form,
    )


def paramset_bc():
    return [{"text": request.view_args["name"]}]


@pipeline_bp.route("/paramsets/<string:params_type>/<string:name>", methods=["GET"])
@register_breadcrumb(
    pipeline_bp, ".paramsets.group.paramset", "", dynamic_list_constructor=paramset_bc
)
def paramset(params_type, name):
    model = config_dct[params_type]["params_model"]
    name = urllib.parse.unquote_plus(name)
    params_name = f"{params_type}_params_name"
    params = (model & {params_name: name}).fetch1()
    return render_template(
        "paramset.html", params_type=params_type, name=name, params=params
    )


@pipeline_bp.route("/specification", methods=["GET"])
@register_breadcrumb(pipeline_bp, ".specifications", "Specifications")
def specifications():
    specs = models.Specification.fetch(
        "specification_params_name", order_by="specification_params_name"
    )
    return render_template("specifications.html", spec_list=specs.tolist())


@pipeline_bp.route("/specification/create", methods=["GET", "POST"])
@register_breadcrumb(pipeline_bp, ".specifications.create", "Create")
def specification_create():
    form = forms.SpecificationForm
    has_params = False

    prefill_data = None
    prefill_name = request.args.get("prefill")
    if prefill_name:
        prefill_data = (
            models.Specification & {"specification_params_name": prefill_name}
        ).fetch1()
        prefill_data["specification_params_name"] += " Copy"

    for data in config_dct.values():
        model = data["params_model"]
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
        form = form(data=prefill_data)
    else:
        form = None

    if request.method == "POST":
        if not form.validate_on_submit():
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
                msg = (
                    f"Error! Specification not created. Attempted to use duplicate "
                    f"name: {form.specification_params_name.data}"
                )
                logger.error(msg)
                flash(msg, category="danger")
            else:
                flash(
                    f'Created new specification "{form.specification_params_name.data}"',
                    category="success",
                )
                url = url_for("pipeline.specifications")
                return redirect(url)

    return render_template("specification_create.html", form=form)


@pipeline_bp.route("/specification/<string:specification_params_name>", methods=["GET"])
@register_breadcrumb(
    pipeline_bp,
    ".specifications.specification",
    "",
    dynamic_list_constructor=spec_bc,
)
def specification(specification_params_name):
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
        "specification.html",
        specification_params_name=specification_params_name,
        params=params,
    )


def proc_bc():
    aname = request.view_args["acquisition_name"]
    sname = request.view_args["specification_params_name"]
    url = url_for(
        "pipeline.processing", acquisition_name=aname, specification_params_name=sname
    )
    return [{"text": sname, "url": url}]


@pipeline_bp.route(
    "/acquisition/<string:acquisition_name>/<string:specification_params_name>",
    methods=["GET"],
)
@register_breadcrumb(
    pipeline_bp,
    ".acquisitions.acquisition.processing",
    "",
    dynamic_list_constructor=proc_bc,
)
def processing(acquisition_name, specification_params_name):
    restrict = {
        "acquisition_name": acquisition_name,
        "specification_params_name": specification_params_name,
    }
    key = ((models.Specification * models.Processing) & restrict).fetch1()
    key = {name: value for name, value in key.items() if value is not None}

    num_rounds = len(models.Acquisition.AcquisitionRound & key)

    stitch_viz_rnds, stitch_tiff_paths = (models.StitchConvertRound & key).fetch(
        "acquisition_round",
        "stitch_convert_round_tiff_path",
        order_by="acquisition_round",
    )
    stitch_tiffs = zip(stitch_viz_rnds, stitch_tiff_paths)
    has_stitch_viz = len(stitch_viz_rnds) == num_rounds

    reg_key = lambda r: encode({**key, "acquisition_round": r})
    reg_rnds = (models.RegisterFullRound & key).fetch("acquisition_round")
    reg_rnds = {r: reg_key(r) for r in reg_rnds}

    reg_viz_rnds, reg_tiff_paths = (models.RegisterConvertRound & key).fetch(
        "acquisition_round",
        "register_convert_round_tiff_path",
        order_by="acquisition_round",
    )
    reg_tiffs = zip(reg_viz_rnds, reg_tiff_paths)
    has_reg_viz = len(reg_viz_rnds) == num_rounds

    has_seg_viz = (
        len(models.NucleusSegmentConvert & key)
        and len(models.CellSegmentConvert & key)
        and len(models.CellExpandConvert & key)
    )

    return render_template(
        "processing.html",
        key=key,
        encoded_key=encode(key),
        stitch_tiffs=stitch_tiffs,
        stitch_viz_rnds=stitch_viz_rnds,
        has_stitch_viz=has_stitch_viz,
        reg_rnds=reg_rnds,
        reg_tiffs=reg_tiffs,
        reg_viz_rnds=reg_viz_rnds,
        has_reg_viz=has_reg_viz,
        has_seg_viz=has_seg_viz,
    )


@pipeline_bp.route("/raw_data_qa/<string:key>", methods=["GET"])
@register_breadcrumb(pipeline_bp, ".raw_data_qa", "Raw Data QA")
def raw_data_qa(key):
    key = decode(key)
    df = (models.RawDataQaRound.Fov & key).fetch(format="frame")

    unique_acqs = sorted(df.index.unique(level="acquisition_name"))
    unique_fovs = sorted(df.index.unique(level="raw_data_qa_round_num"))
    unique_rnds = sorted(df.index.unique(level="acquisition_round"))
    unique_chns = sorted(df.index.unique(level="raw_data_qa_round_channel"))

    script, div = None, None
    x_range, y_range = None, None

    plots = []
    for acq in unique_acqs:
        for fov in unique_fovs:
            for rnd in unique_rnds:
                plots_chn = []
                for chn in unique_chns:
                    data = df.loc[(acq, rnd, chn, fov), "raw_data_qa_round_image"]
                    data = np.flipud(data)

                    plot = plotting.figure(
                        title=f"FOV {fov} Round {rnd} Channel {chn}",
                        tooltips=[
                            ("x", "$x{int}"),
                            ("y", "$y{int}"),
                            ("value", "@image{int}"),
                        ],
                        active_scroll="wheel_zoom",
                        match_aspect=True,
                        plot_height=300,
                        plot_width=300,
                        x_range=x_range,
                        y_range=y_range,
                        x_axis_label="x",
                        y_axis_label="y",
                    )

                    plot.x_range.range_padding = 0
                    plot.y_range.range_padding = 0

                    low, high = np.quantile(data, [0.001, 0.999])
                    # low, high = data.min(), data.max()
                    color_mapper = bokeh_models.LinearColorMapper(
                        palette="Viridis256", low=low, high=high
                    )

                    plot.image(
                        image=[data],
                        y=0,
                        x=0,
                        dh=data.shape[0],
                        dw=data.shape[1],
                        color_mapper=color_mapper,
                    )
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
        data = (models.RegisterFullRound & key).fetch1("register_full_round_shifts")
    except dj.DataJointError as err:
        return "Register qa not available: %s\n%s" % (key, err), 500

    x_range, y_range = (0, data.shape[3]), (data.shape[2], 0)

    plots = []
    for chn, data_chn in enumerate(data):
        for z_slice in range(data_chn.shape[0]):
            plots_slice = []
            for idx, dim in enumerate(["z", "y", "x"]):
                data_dim = np.flipud(data_chn[z_slice, ..., idx])
                plot = plotting.figure(
                    title=f"Z-slice {z_slice} Chan {chn} {dim}",
                    tooltips=[
                        ("x_block", "$x{int}"),
                        ("y_block", "$y{int}"),
                        ("value", "@image{0.1}"),
                    ],
                    active_scroll="wheel_zoom",
                    match_aspect=True,
                    plot_height=200,
                    plot_width=200,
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
                    width=10,
                )
                plot.add_layout(color_bar, "right")

                plot.image(
                    image=[data_dim],
                    y=data_dim.shape[0],
                    x=0,
                    dh=data_dim.shape[0],
                    dw=data_dim.shape[1],
                    palette="Viridis256",
                )
                plot.grid.grid_line_width = 0

                x_range, y_range = plot.x_range, plot.y_range
                plots_slice.append(plot)
            plots.append(plots_slice)

    plots = layouts.gridplot(plots, toolbar_location=None)
    script, div = embed.components(plots)

    return render_template("register_qa.html", key=key, script=script, div=div)


@pipeline_bp.route("/stitch_viz/<string:key>/<string:kind>")
@pipeline_bp.route("/stitch_viz/<string:key>/<string:kind>/<int:rnd>")
def stitch_viz(key, kind, rnd=None):
    viz = visualization.MultiRoundViz(
        models.StitchConvertRound,
        models.Acquisition.AcquisitionChannel,
        "stitch_convert_round_viz",
    )
    return viz_common(viz, key, kind, rnd)


@pipeline_bp.route("/register_viz/<string:key>/<string:kind>")
@pipeline_bp.route("/register_viz/<string:key>/<string:kind>/<int:rnd>")
def register_viz(key, kind, rnd=None):
    viz = visualization.MultiRoundViz(
        models.RegisterConvertRound,
        models.Acquisition.AcquisitionChannel,
        "register_convert_round_viz",
    )
    return viz_common(viz, key, kind, rnd)


def viz_common(viz, key, kind, rnd=None):
    key = decode(key)
    if rnd is not None:
        key["acquisition_round"] = rnd
        state = viz.round_viz(key, kind)
    else:
        state = viz.full_viz(key, kind)
    return viewer_redirect(state)


@pipeline_bp.route("/segment_viz/<string:key>/<string:kind>", methods=["GET"])
def segment_viz(key, kind):
    key = decode(key)
    try:
        state = visualization.segment_viz(models, key, kind)
    except (dj.DataJointError, ValueError) as err:
        return "Link not available: %s %s\n%s" % (key, kind, err), 500
    return viewer_redirect(state)


def viewer_redirect(state):
    viewer_url = os.environ["STARMAP_VIEWER"]
    ngauth_server = os.environ.get("STARMAP_NGAUTH_SERVER")

    if ngauth_server:
        state.cross_section_scale = 5e-6  # set a zoom level
        updated_prefix = f"gs+ngauth+{ngauth_server}/"
        for layer in state.layers:
            for source in layer.source:
                source.url = source.url.replace("gs://", updated_prefix)

    url = url_state.to_url(state, viewer_url)
    return redirect(url)
