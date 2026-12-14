from flask import Blueprint, abort, render_template, request

from .. import db
from ..models import Author, Publication, author_publication

authors_bp = Blueprint("authors", __name__)

PER_PAGE = 25


@authors_bp.route("/authors")
def list_authors():
    page = request.args.get("page", 1, type=int)
    search = request.args.get("q", "").strip()
    sort = request.args.get("sort", "name")

    pub_count = (
        db.session.query(
            author_publication.c.author_id,
            db.func.count(author_publication.c.publication_id).label("cnt"),
        )
        .group_by(author_publication.c.author_id)
        .subquery()
    )

    query = Author.query.outerjoin(pub_count, Author.id == pub_count.c.author_id)
    if search:
        query = query.filter(Author.full_name.ilike(f"%{search}%"))
    if sort == "pubs":
        query = query.order_by(db.func.coalesce(pub_count.c.cnt, 0).desc(), Author.full_name)
    else:
        query = query.order_by(Author.full_name)

    query = query.with_entities(Author, db.func.coalesce(pub_count.c.cnt, 0).label("pub_count"))
    pagination = query.paginate(page=page, per_page=PER_PAGE, error_out=False)
    return render_template("authors.html", pagination=pagination, search=search, sort=sort)


@authors_bp.route("/authors/<int:author_id>")
def author_detail(author_id):
    author = Author.query.get_or_404(author_id)
    publications = (
        Publication.query.join(Publication.authors)
        .filter(Author.id == author.id)
        .order_by(Publication.year.desc().nullslast())
        .all()
    )
    return render_template("author_detail.html", author=author, publications=publications)
