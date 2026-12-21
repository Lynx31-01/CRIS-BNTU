from datetime import datetime, timezone

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from .. import db
from ..models import ImportRun
from ..services import elibrary, openalex, scopus
from ..services.sync import run_import

importers_bp = Blueprint("importers", __name__)


def _source_status():
    config = current_app.config
    scopus_has_key = bool(config.get("SCOPUS_API_KEY"))
    scopus_has_affiliation = bool(
        config.get("SCOPUS_AFFIL_ID") or config.get("SCOPUS_AFFIL_QUERY")
    )
    return {
        "openalex": {
            "ready": bool(config.get("OPENALEX_INSTITUTION_ID")),
            "detail": (
                "API-ключ настроен"
                if config.get("OPENALEX_API_KEY")
                else "Доступен базовый режим; для полной выгрузки настройте API-ключ"
            ),
        },
        "scopus": {
            "ready": scopus_has_key and scopus_has_affiliation,
            "key_configured": scopus_has_key,
            "affiliation_configured": scopus_has_affiliation,
            "detail": (
                "Ключ и аффилиация найдены в настройках."
                if scopus_has_key and scopus_has_affiliation
                else (
                    "API-ключ найден. Укажите AF-ID в форме или добавьте "
                    "SCOPUS_AFFIL_ID в .env."
                    if scopus_has_key
                    else "Flask не видит SCOPUS_API_KEY. Проверьте .env и перезапустите сервер."
                )
            ),
        },
        "elibrary": {
            "ready": True,
            "detail": "Загрузка файла CSV или XLSX",
        },
        "wos": {
            "ready": False,
            "detail": "Подключение API пока не настроено",
        },
    }


def _start_run(source, params):
    run = ImportRun(source=source, params=(params or "")[:500])
    db.session.add(run)
    db.session.commit()
    return run.id


def _finish_run(run_id, status, created=0, updated=0, error=None):
    run = db.session.get(ImportRun, run_id)
    if run is None:
        return

    run.status = status
    run.created_count = created
    run.updated_count = updated
    run.error_message = str(error)[:4000] if error else None
    run.finished_at = datetime.now(timezone.utc)
    db.session.commit()


def _validate_years(year_from, year_to):
    if year_from is not None and year_to is not None and year_from > year_to:
        raise ValueError("Начальный год не может быть больше конечного года")


def _fail_import(run_id, source_label, exc):
    db.session.rollback()
    _finish_run(run_id, "error", error=str(exc))
    current_app.logger.exception("%s import failed", source_label)
    flash(f"Ошибка импорта {source_label}: {exc}", "error")


@importers_bp.route("/import")
def index():
    runs = ImportRun.query.order_by(ImportRun.started_at.desc()).limit(20).all()
    return render_template(
        "import.html",
        runs=runs,
        config=current_app.config,
        source_status=_source_status(),
    )


@importers_bp.route("/import/openalex", methods=["POST"])
def import_openalex():
    config = current_app.config
    institution_id = (
        request.form.get("institution_id", "").strip()
        or config.get("OPENALEX_INSTITUTION_ID", "")
    )
    year_from = request.form.get("year_from", type=int)
    year_to = request.form.get("year_to", type=int)
    try:
        _validate_years(year_from, year_to)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("importers.index"))

    if not institution_id:
        flash("Укажите OpenAlex ID организации.", "error")
        return redirect(url_for("importers.index"))

    params = f"institution={institution_id}; years={year_from or 'начало'}-{year_to or 'текущий'}"
    run_id = _start_run("OpenAlex", params)

    try:
        info = openalex.get_institution(institution_id)
        works = (
            openalex.normalize_work(work)
            for work in openalex.iter_works(
                info["id"],
                year_from=year_from,
                year_to=year_to,
                mailto=request.form.get("mailto", "").strip()
                or config.get("OPENALEX_MAILTO")
                or "",
                api_key=config.get("OPENALEX_API_KEY") or None,
            )
        )
        created, updated = run_import("OpenAlex", params, works)
        _finish_run(run_id, "ok", created, updated)
        flash(
            f"OpenAlex ({info['display_name']}): добавлено {created}, обновлено {updated}.",
            "success",
        )
    except Exception as exc:
        _fail_import(run_id, "OpenAlex", exc)

    return redirect(url_for("importers.index"))


@importers_bp.route("/import/scopus", methods=["POST"])
def import_scopus():
    config = current_app.config
    affiliation = (
        request.form.get("affil", "").strip()
        or config.get("SCOPUS_AFFIL_ID", "")
        or config.get("SCOPUS_AFFIL_QUERY", "")
    )
    year_from = request.form.get("year_from", type=int)
    year_to = request.form.get("year_to", type=int)
    try:
        _validate_years(year_from, year_to)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("importers.index"))

    if not config.get("SCOPUS_API_KEY"):
        flash("Не настроен SCOPUS_API_KEY в файле .env.", "error")
        return redirect(url_for("importers.index"))
    if not affiliation:
        flash("Укажите Scopus Affiliation ID или название организации.", "error")
        return redirect(url_for("importers.index"))

    params = f"affiliation={affiliation}; years={year_from or 'начало'}-{year_to or 'текущий'}"
    run_id = _start_run("Scopus", params)

    try:
        works = scopus.search_works(
            affiliation,
            config,
            year_from=year_from,
            year_to=year_to,
        )
        created, updated = run_import("Scopus", params, works)
        _finish_run(run_id, "ok", created, updated)
        flash(f"Scopus: добавлено {created}, обновлено {updated}.", "success")
    except Exception as exc:
        _fail_import(run_id, "Scopus", exc)

    return redirect(url_for("importers.index"))


@importers_bp.route("/import/elibrary", methods=["POST"])
def import_elibrary():
    uploaded_file = request.files.get("file")
    if not uploaded_file or not uploaded_file.filename:
        flash("Сначала выберите CSV или XLSX-файл выгрузки РИНЦ.", "error")
        return redirect(url_for("importers.index"))

    filename = uploaded_file.filename.strip()
    if not filename.lower().endswith((".csv", ".xlsx")):
        flash("Поддерживаются только CSV и XLSX. Формат XLS сохраните как XLSX.", "error")
        return redirect(url_for("importers.index"))

    run_id = _start_run("РИНЦ / eLibrary", filename)

    try:
        rows = elibrary.read_rows(uploaded_file)
        normalized = [
            item
            for item in (elibrary.normalize_row(row) for row in rows)
            if item
        ]
        if not normalized:
            raise elibrary.ElibraryError(
                "В файле не найдено публикаций. Проверьте заголовки столбцов и формат выгрузки."
            )

        created, updated = run_import("РИНЦ", filename, normalized)
        _finish_run(run_id, "ok", created, updated)
        flash(
            f"РИНЦ / eLibrary: обработано {len(normalized)} строк; "
            f"добавлено {created}, обновлено {updated}.",
            "success",
        )
    except Exception as exc:
        _fail_import(run_id, "РИНЦ / eLibrary", exc)

    return redirect(url_for("importers.index"))
