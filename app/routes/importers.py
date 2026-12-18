import logging
from datetime import datetime, timezone

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from .. import db
from ..models import ImportRun
from ..services import elibrary, openalex, scopus
from ..services.sync import run_import

importers_bp = Blueprint("importers", __name__)
logger = logging.getLogger(__name__)


def _finish(run, status, created=None, updated=None, error=None):
    if created is not None:
        run.created_count = created
    if updated is not None:
        run.updated_count = updated
    run.status = status
    run.error_message = error[:4000] if error else None
    run.finished_at = datetime.now(timezone.utc)
    db.session.commit()


def _save_progress(run, created, updated):
    run.created_count = created
    run.updated_count = updated
    db.session.commit()


def _validate_years(year_from, year_to):
    if year_from and year_to and year_from > year_to:
        raise ValueError("Год начала не может быть больше года окончания")


@importers_bp.route("/import")
def index():
    runs = ImportRun.query.order_by(ImportRun.started_at.desc()).limit(20).all()
    return render_template("import.html", runs=runs, config=current_app.config)


@importers_bp.route("/import/openalex", methods=["POST"])
def import_openalex():
    institution_id = (
        request.form.get("institution_id", "").strip()
        or current_app.config["OPENALEX_INSTITUTION_ID"]
    )
    year_from = request.form.get("year_from", type=int)
    year_to = request.form.get("year_to", type=int)
    params = f"institution={institution_id}; years={year_from}-{year_to}"

    run = ImportRun(source="OpenAlex", params=params)
    db.session.add(run)
    db.session.commit()

    try:
        _validate_years(year_from, year_to)
        info = openalex.get_institution(
            institution_id,
            api_key=current_app.config.get("OPENALEX_API_KEY") or None,
        )
        works = (
            openalex.normalize_work(work)
            for work in openalex.iter_works(
                info["id"],
                year_from=year_from,
                year_to=year_to,
                api_key=current_app.config.get("OPENALEX_API_KEY") or None,
            )
        )
        created, updated = run_import(
            "OpenAlex",
            params,
            works,
            progress_callback=lambda c, u: _save_progress(run, c, u),
        )
        _finish(run, "ok", created, updated)
        flash(
            f"OpenAlex: добавлено {created}, обновлено {updated} ({info['display_name']})",
            "success",
        )
    except Exception as exc:
        db.session.rollback()
        logger.exception("OpenAlex import failed")
        _finish(run, "error", created=run.created_count, updated=run.updated_count, error=str(exc))
        flash(f"Ошибка импорта OpenAlex: {exc}", "error")

    return redirect(url_for("importers.index"))


@importers_bp.route("/import/scopus", methods=["POST"])
def import_scopus():
    affil = (
        request.form.get("affil", "").strip()
        or current_app.config.get("SCOPUS_AFFIL_ID")
        or current_app.config.get("SCOPUS_AFFIL_QUERY")
    )
    year_from = request.form.get("year_from", type=int)
    year_to = request.form.get("year_to", type=int)
    params = f"affil={affil}; years={year_from}-{year_to}"

    run = ImportRun(source="Scopus", params=params)
    db.session.add(run)
    db.session.commit()

    try:
        _validate_years(year_from, year_to)
        works = scopus.search_works(
            affil,
            current_app.config,
            year_from=year_from,
            year_to=year_to,
        )
        created, updated = run_import(
            "Scopus",
            params,
            works,
            progress_callback=lambda c, u: _save_progress(run, c, u),
        )
        _finish(run, "ok", created, updated)
        flash(f"Scopus: добавлено {created}, обновлено {updated}", "success")
    except Exception as exc:
        db.session.rollback()
        logger.exception("Scopus import failed")
        _finish(run, "error", created=run.created_count, updated=run.updated_count, error=str(exc))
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
        if not file.filename.lower().endswith((".csv", ".xlsx")):
            raise elibrary.ElibraryError("Поддерживаются только CSV и XLSX")
        rows = elibrary.read_rows(file)
        normalized = [
            record
            for record in (elibrary.normalize_row(row) for row in rows)
            if record
        ]
        if not normalized:
            raise elibrary.ElibraryError(
                "В файле не найдено публикаций. Проверьте заголовок столбца «Название»."
            )
        created, updated = run_import(
            "РИНЦ",
            run.params,
            normalized,
            progress_callback=lambda c, u: _save_progress(run, c, u),
        )
        _finish(run, "ok", created, updated)
        flash(f"РИНЦ: добавлено {created}, обновлено {updated}", "success")
    except Exception as exc:
        db.session.rollback()
        logger.exception("eLibrary import failed")
        _finish(run, "error", created=run.created_count, updated=run.updated_count, error=str(exc))
        flash(f"Ошибка импорта РИНЦ: {exc}", "error")

    return redirect(url_for("importers.index"))
