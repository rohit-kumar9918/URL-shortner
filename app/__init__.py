"""Application factory: wires the three layers together."""
import os

from flask import Flask

from .repository import UrlRepository
from .routes import bp
from .service import UrlService


def create_app(test_config=None):
    app = Flask(__name__)
    project_dir = os.path.dirname(app.root_path)
    app.config["DATABASE"] = os.path.join(project_dir, "urls.db")
    if test_config:
        app.config.update(test_config)

    repo = UrlRepository(app.config["DATABASE"])          # bottom layer
    app.extensions["url_service"] = UrlService(repo)       # middle layer gets the repo
    app.register_blueprint(bp)                             # top layer finds the service
    return app
