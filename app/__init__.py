# """Application factory: wires the three layers together."""
# import os

# from flask import Flask

# from .repository import UrlRepository
# from .routes import bp
# from .service import UrlService


# def create_app(test_config=None):
#     app = Flask(__name__)
#     project_dir = os.path.dirname(app.root_path)
#     app.config["DATABASE"] = os.path.join(project_dir, "urls.db")
#     if test_config:
#         app.config.update(test_config)

#     repo = UrlRepository(app.config["DATABASE"])          # bottom layer
#     app.extensions["url_service"] = UrlService(repo)       # middle layer gets the repo
#     app.register_blueprint(bp)                             # top layer finds the service
#     return app


"""Application factory: wires the three layers together."""
import os

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from .repository import UrlRepository
from .routes import bp
from .service import UrlService


def create_app(test_config=None):
    app = Flask(__name__)
    project_dir = os.path.dirname(app.root_path)
    # DATABASE_PATH lets the server choose where the database file lives
    app.config["DATABASE"] = os.environ.get(
        "DATABASE_PATH", os.path.join(project_dir, "urls.db")
    )
    if test_config:
        app.config.update(test_config)

    # Behind a hosting proxy, Flask would think requests are plain http and build
    # "http://..." short links. ProxyFix makes it trust the proxy's https headers.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

    repo = UrlRepository(app.config["DATABASE"])
    app.extensions["url_service"] = UrlService(repo)
    app.register_blueprint(bp)
    return app