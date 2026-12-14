import io
from datetime import datetime, timezone

from flask import Blueprint, flash, redirect, render_template, request, url_for

from .. import db
from ..models import ImportRun
from ..services import elibrary, openalex, scopus
from ..services.sync import run_import

importers_bp = Blueprint("importers", __name__)


def _finish(run, status, created=0, updated=0, error=None):
    run.status = status
    run.created_count = created
    run.updated_count = updated
    run.error_message = error
    run.finished_at = datetime.now(timezone.utc)
    db.session.commit()


@importers_bp.route("/import")
def index():
    runs = ImportRun.query.order_by(ImportRun.started_at.desc()).limit(20).all()
    return render_template("import.html", runs=runs)


@importers_bp.route("/import/openalex", methods=["POST"])
def import_openalex():
    from config import Config

    institution_id = request.form.get("institution_id", "").strip()
    year_from = request.form.get("year_from", type=int)
    year_to = request.form.get("year_to", type=int)
    mailto = request.form.get("mailto", "").strip() or None
    params = f"institution={institution_id}; years={year_from}-{year_to}"

    run = ImportRun(source="OpenAlex", params=params)
    db.session.add(run)
    db.session.commit()

    try:
        info = openalex.get_institution(institution_id)
        works = map(
            openalex.normalize_work,
            openalex.iter_works(
                info["id"],
                year_from=year_from,
                year_to=year_to,
                mailto=mailto,
                api_key=Config.OPENALEX_API_KEY or None,
            ),
        )
        created, updated = run_import("OpenAlex", params, works)
        _finish(run, "ok", created, updated)
        flash(f"OpenAlex: добавлено {created}, обновлено {updated} ({info['display_name']})", "success")
    except Exception as exc:
        db.session.rollback()
        _finish(run, "error", error=str(exc))
        flash(f"Ошибка импорта OpenAlex: {exc}", "error")
    return redirect(url_for("importers.index"))


@importers_bp.route("/import/scopus", methods=["POST"])
def import_scopus():
    from config import Config

    affil = (
        request.form.get("affil", "").strip()
        or Config.SCOPUS_AFFIL_QUERY
        or Config.SCOPUS_AFFIL_ID
    )
    year_from = request.form.get("year_from", type=int)
    year_to = request.form.get("year_to", type=int)
    params = f"affil={affil}; years={year_from}-{year_to}"

    run = ImportRun(source="Scopus", params=params)
    db.session.add(run)
    db.session.commit()

    try:
        works = scopus.search_works(affil, Config, year_from=year_from, year_to=year_to)
        created, updated = run_import("Scopus", params, works)
        _finish(run, "ok", created, updated)
        flash(f"Scopus: добавлено {created}, обновлено {updated}", "success")
    except Exception as exc:
        db.session.rollback()
        _finish(run, "error", error=str(exc))
        flash(f"Ошибка импорта Scopus: {exc}", "error")
    return redirect(url_for("importers.index"))


@importers_bp.route("/import/elibrary", methods=["POST"])
def import_elibrary():
    file = request.files.get("file")
    run = ImportRun(source="РИНЦ (eLibrary)", params=file.filename if file else "")
    db.session.add(run)
    db.session.commit()

    try:
        if not file or not file.filename:
            raise elibrary.ElibraryError("Файл не выбран")
        rows = elibrary.read_rows(file)
        normalized = [r for r in (elibrary.normalize_row(row) for row in rows) if r]
        created, updated = run_import("РИНЦ", run.params, normalized)
        _finish(run, "ok", created, updated)
        flash(f"РИНЦ: добавлено {created}, обновлено {updated}", "success")
    except Exception as exc:
        db.session.rollback()
        _finish(run, "error", error=str(exc))
        flash(f"Ошибка импорта РИНЦ: {exc}", "error")
    return redirect(url_for("importers.index"))
