"""Website for monitoring and interacting with STARmap pipeline."""
import os
import urllib.parse

import numpy as np
import stringcase
from app.core.pipeline import pipeline_bp
from flask import Flask, abort, redirect, request, session, url_for
from flask_breadcrumbs import Breadcrumbs
from flask_dance.contrib.github import github, make_github_blueprint
from flask_moment import Moment

# For testing locally without https
os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

app = Flask(__name__)
Breadcrumbs(app=app)
Moment(app)

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
app.config["MOMENT_DEFAULT_FORMAT"] = "YYYY-MM-DD HH:mm"

allowed_github_users = [
    "chrisroat",
    "deissero",
    "erichamc",
    "weallen",
    "yiming7chen",
    "Yiming7Chen",
]

if "FRONTEND_CLIENT_ID" in os.environ:
    # The before_request setup needs to happen *before* the blueprints are registered below.
    @pipeline_bp.before_request
    def check_valid_login():
        # The main page does not need authorization.  It is used
        # by health and readiness monitors.
        if request.path == "/":
            return
        if not github.authorized:
            session["next_url"] = request.url
            return redirect(url_for("github.login"))
        resp = github.get("/user")
        if not resp.ok:
            abort(401)
        data = resp.json()
        if data["login"] not in allowed_github_users:
            abort(403)

    github_bp = make_github_blueprint(
        client_id=os.environ["FRONTEND_CLIENT_ID"],
        client_secret=os.environ["FRONTEND_CLIENT_SECRET"],
    )
    app.register_blueprint(github_bp, url_prefix="/login")

app.register_blueprint(pipeline_bp)


@app.template_filter("param_get")
def param_get_filter(val):
    if val is None:
        return ""
    if isinstance(val, tuple):
        return ", ".join(str(v) for v in val)
    if isinstance(val, np.ndarray):
        text = f"array of shape {val.shape}"
        if val.size < 100_000:
            np.set_printoptions(edgeitems=40, linewidth=100000)
            return text + f": <pre>{val}</pre>"
    return val


@app.template_filter("param_list")
def param_list_filter(val):
    if val is None:
        return ""
    if isinstance(val, tuple):
        return ", ".join(str(v) for v in val)
    if isinstance(val, np.ndarray):
        return f"array of shape {val.shape}"
    return val


@app.template_filter("param_name")
def param_name_filter(val):
    if val is None:
        return ""
    suffix = "_params_name"
    if val.endswith(suffix):
        return val[: -len(suffix)]
    return val


@app.template_filter("quote_plus")
def quote_plus_filter(val):
    return urllib.parse.quote_plus(val)


@app.template_filter("titlecase")
def titlecase_filter(val):
    return stringcase.titlecase(val)


@app.template_filter("titlecasens")
def titlecasens_filter(val):
    return stringcase.titlecase(val).replace(" ", "")


@app.template_filter("cross")
def cross_filter(val):
    return " x ".join(str(v) for v in val)


if __name__ == "__main__":
    # Only for debugging while developing.
    # Production will run the app directly, without calling main.
    app.run(host="0.0.0.0", debug=True, port=80)
