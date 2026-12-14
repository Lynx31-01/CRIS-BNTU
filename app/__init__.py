from flask import Flask

from config import Config
from .models import db


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.jinja_env.add_extension("jinja2.ext.do")

    db.init_app(app)

    from .routes.main import main_bp
    from .routes.authors import authors_bp
    from .routes.publications import publications_bp
    from .routes.importers import importers_bp
    from .routes.reports import reports_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(authors_bp)
    app.register_blueprint(publications_bp)
    app.register_blueprint(importers_bp)
    app.register_blueprint(reports_bp)

    with app.app_context():
        db.create_all()

    return app
