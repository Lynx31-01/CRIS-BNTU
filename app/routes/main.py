from flask import Blueprint, render_template

from .. import db
from ..models import Author, Publication, PublicationSourceRecord
from ..services.sync import SOURCE_ID_FIELDS

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    total_pubs = Publication.query.count()
    total_authors = Author.query.count()
    years = (
        db.session.query(Publication.year, db.func.count(Publication.id))
        .filter(Publication.year.isnot(None))
        .group_by(Publication.year)
        .order_by(Publication.year.desc())
        .limit(10)
        .all()
    )
    years = sorted(years, key=lambda x: x[0])
    top_cited = (
        Publication.query.filter(Publication.cited_by_count.isnot(None))
        .order_by(Publication.cited_by_count.desc())
        .limit(10)
        .all()
    )
    total_citations = db.session.query(
        db.func.coalesce(db.func.sum(Publication.cited_by_count), 0)
    ).scalar()
    oa_count = Publication.query.filter(Publication.open_access.is_(True)).count()

    source_counts = dict(
        db.session.query(
            PublicationSourceRecord.source,
            db.func.count(db.func.distinct(PublicationSourceRecord.publication_id)),
        )
        .group_by(PublicationSourceRecord.source)
        .all()
    )

    return render_template(
        "index.html",
        total_pubs=total_pubs,
        total_authors=total_authors,
        total_citations=total_citations,
        oa_count=oa_count,
        years=years,
        top_cited=top_cited,
        source_counts=source_counts,
    )
