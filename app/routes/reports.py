import csv
import io

from flask import Blueprint, Response, render_template

from .. import db
from ..models import Author, Publication

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/reports")
def index():
    by_year = (
        db.session.query(Publication.year, db.func.count(Publication.id))
        .filter(Publication.year.isnot(None))
        .group_by(Publication.year)
        .order_by(Publication.year.desc())
        .all()
    )
    by_type = (
        db.session.query(Publication.pub_type, db.func.count(Publication.id))
        .filter(Publication.pub_type.isnot(None))
        .group_by(Publication.pub_type)
        .order_by(db.func.count(Publication.id).desc())
        .all()
    )
    by_source = (
        db.session.query(Publication.source_name, db.func.count(Publication.id))
        .filter(Publication.source_name.isnot(None))
        .group_by(Publication.source_name)
        .order_by(db.func.count(Publication.id).desc())
        .limit(20)
        .all()
    )
    top_authors = (
        db.session.query(
            Author,
            db.func.count(Publication.id).label("pub_count"),
        )
        .join(Author.publications)
        .group_by(Author.id)
        .order_by(db.func.count(Publication.id).desc())
        .limit(20)
        .all()
    )
    return render_template(
        "reports.html",
        by_year=by_year,
        by_type=by_type,
        by_source=by_source,
        top_authors=top_authors,
    )


def _csv_response(rows, header, filename):
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    output = "\ufeff" + buffer.getvalue()
    return Response(
        output,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@reports_bp.route("/reports/publications.csv")
def publications_csv():
    rows = [
        [
            p.year,
            p.title,
            p.pub_type,
            "; ".join(a.full_name for a in p.authors),
            p.source_name,
            p.doi,
            p.cited_by_count,
            "Да" if p.open_access else "Нет",
        ]
        for p in Publication.query.order_by(Publication.year.desc().nullslast()).all()
    ]
    return _csv_response(
        rows,
        ["Год", "Название", "Тип", "Авторы", "Издание", "DOI", "Цитирований", "Открытый доступ"],
        "publications_bntu.csv",
    )


@reports_bp.route("/reports/authors.csv")
def authors_csv():
    rows = [
        [a.id, a.full_name, a.affiliation, a.orcid or "", a.openalex_id or "", a.scopus_id or "", a.publications_count]
        for a in Author.query.order_by(Author.full_name).all()
    ]
    return _csv_response(
        rows,
        ["ID", "ФИО", "Организация", "ORCID", "OpenAlex ID", "Scopus ID", "Публикаций"],
        "authors_bntu.csv",
    )
