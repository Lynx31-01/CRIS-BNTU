from flask import Blueprint, render_template, request

from .. import db
from ..models import Publication

publications_bp = Blueprint("publications", __name__)

PER_PAGE = 25


@publications_bp.route("/publications")
def list_publications():
    page = request.args.get("page", 1, type=int)
    search = request.args.get("q", "").strip()
    year = request.args.get("year", type=int)
    pub_type = request.args.get("type", "").strip()
    source = request.args.get("source", "").strip()
    sort = request.args.get("sort", "year_desc")

    query = Publication.query
    if search:
        pattern = f"%{search}%"
        query = query.filter(Publication.title.ilike(pattern) | Publication.doi.ilike(pattern))
    if year:
        query = query.filter(Publication.year == year)
    if pub_type:
        query = query.filter(Publication.pub_type == pub_type)
    if source:
        query = query.filter(Publication.source_name == source)

    order = {
        "year_desc": Publication.year.desc().nullslast(),
        "year_asc": Publication.year.asc().nullsfirst(),
        "cited_desc": Publication.cited_by_count.desc(),
        "title": Publication.title,
    }
    query = query.order_by(order.get(sort, order["year_desc"]))

    pagination = query.paginate(page=page, per_page=PER_PAGE, error_out=False)

    years = [y[0] for y in db.session.query(Publication.year).distinct().filter(Publication.year.isnot(None)).order_by(Publication.year.desc())]
    types = [t[0] for t in db.session.query(Publication.pub_type).distinct().filter(Publication.pub_type.isnot(None)).order_by(Publication.pub_type)]
    sources = [
        s[0]
        for s in db.session.query(Publication.source_name)
        .distinct()
        .filter(Publication.source_name.isnot(None))
        .order_by(Publication.source_name)
    ]

    return render_template(
        "publications.html",
        pagination=pagination,
        search=search,
        year=year,
        pub_type=pub_type,
        source=source,
        sort=sort,
        years=years,
        types=types,
        sources=sources,
    )
