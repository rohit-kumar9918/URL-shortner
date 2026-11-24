"""HTTP layer: translates requests into service calls and results into responses."""
from flask import Blueprint, current_app, jsonify, redirect, render_template, request

from .errors import ShortenerError

bp = Blueprint("main", __name__)


def _service():
    return current_app.extensions["url_service"]


def _public(record: dict) -> dict:
    """Shape a database record into what the API returns."""
    return {
        "code": record["code"],
        "short_url": request.host_url + record["code"],
        "original_url": record["original_url"],
        "created_at": record["created_at"],
        "expires_at": record["expires_at"],
        "click_count": record["click_count"],
    }


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/health")
def health():
    return jsonify(status="ok")


@bp.post("/api/shorten")
def shorten():
    data = request.get_json(silent=True) or {}
    record = _service().shorten(
        data.get("url"), data.get("alias"), data.get("expires_in_days")
    )
    return jsonify(_public(record)), 201


@bp.get("/api/stats/<code>")
def stats(code):
    return jsonify(_public(_service().stats(code)))


@bp.get("/<code>")
def follow(code):
    original_url = _service().resolve(code)
    # 302 (temporary) so browsers do NOT cache it and every click reaches us to be counted.
    return redirect(original_url, code=302)


@bp.app_errorhandler(ShortenerError)
def handle_shortener_error(error):
    return jsonify(error=str(error)), error.status_code
