"""Website for monitoring and interacting with STARmap pipeline."""
import logging
import os
import urllib.parse

import numpy as np
import stringcase
from app.core.pipeline import pipeline_bp
from flask import Flask, abort, redirect, request, session, url_for
from flask_breadcrumbs import Breadcrumbs
from flask_dance.consumer import oauth_authorized
from flask_dance.contrib.google import google, make_google_blueprint
from flask_moment import Moment
from oauthlib.oauth2.rfc6749.errors import TokenExpiredError

logger = logging.getLogger(__name__)

app = Flask(__name__)
Breadcrumbs(app=app)
Moment(app)

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
app.config["MOMENT_DEFAULT_FORMAT"] = "YYYY-MM-DD HH:mm"

allowed_users = set(os.environ.get("FRONTEND_USERS", "").split(","))

if "FRONTEND_CLIENT_ID" in os.environ:
    # The before_request setup needs to happen *before* the blueprints are registered below.
    @pipeline_bp.before_request
    def check_valid_login():
        # The main page does not need authorization.  It is used
        # by health and readiness monitors.
        if request.path == "/":
            return
        if not google.authorized:
            session["next_url"] = request.url
            return redirect(url_for("google.login"))
        if "next_url" in session:
            del session["next_url"]
        try:
            resp = google.get("/oauth2/v1/userinfo")
        except TokenExpiredError as e:
            logger.error("Redirecting because of expired token: %s", str(e))
            return redirect(url_for("google.login"))
        if not resp.ok:
            abort(401)
        data = resp.json()
        session["authorized_email"] = data["email"]
        if data["email"] not in allowed_users:
            abort(403)

    @oauth_authorized.connect
    def redirect_to_next_url(blueprint, token):
        blueprint.token = token
        next_url = session["next_url"]
        return redirect(next_url)

    auth_bp = make_google_blueprint(
        client_id=os.environ["FRONTEND_CLIENT_ID"],
        client_secret=os.environ["FRONTEND_CLIENT_SECRET"],
        scope=[
            "https://www.googleapis.com/auth/userinfo.email",
            "https://www.googleapis.com/auth/userinfo.profile",
            "openid",
        ],
    )
    app.register_blueprint(auth_bp, url_prefix="/login")

    @app.route("/logout")
    def logout():
        token = auth_bp.token["access_token"]
        resp = google.post(
            "https://accounts.google.com/o/oauth2/revoke",
            params={"token": token},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        assert resp.ok, resp.text
        del auth_bp.token
        del session["authorized_email"]
        if "next_url" in session:
            del session["next_url"]
        return redirect("/")

    @app.context_processor
    def inject_vars():
        return {
            "authorized_email": session.get("authorized_email"),
        }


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
