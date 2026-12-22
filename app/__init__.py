import ipaddress

from flask import Flask, abort, request
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import text

from config import Config
from .models import db

migrate = Migrate()
csrf = CSRFProtect()


def _is_loopback(address):
    try:
        return ipaddress.ip_address(address or "").is_loopback
    except ValueError:
        return False


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.jinja_env.add_extension("jinja2.ext.do")

    db.init_app(app)
    migrate.init_app(app, db, compare_type=True)
    csrf.init_app(app)

    @app.before_request
    def restrict_to_local_machine():
        # Authentication and user roles are not implemented yet.
        # Keep all routes local-only until that work is completed.
        if not app.config.get("ALLOW_REMOTE_ACCESS", False):
            if not _is_loopback(request.remote_addr):
                abort(403)

    @app.get("/health")
    def health():
        try:
            db.session.execute(text("SELECT 1"))
            return {"status": "ok", "database": "connected"}, 200
        except Exception:
            app.logger.exception("Database health check failed")
            return {"status": "error", "database": "unavailable"}, 503

    from .routes.main import main_bp
    from .routes.authors import authors_bp
    from .routes.publications import publications_bp
    from .routes.importers import importers_bp
    from .routes.reports import reports_bp
    from .routes.staff import staff_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(authors_bp)
    app.register_blueprint(publications_bp)
    app.register_blueprint(importers_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(staff_bp)

    return app
