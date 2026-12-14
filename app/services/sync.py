from .. import db
from ..models import Author, Publication, author_publication


def upsert_author(data):
    author = None
    for key in ("openalex_id", "scopus_id", "elibrary_id", "orcid"):
        value = data.get(key)
        if not value:
            continue
        column = getattr(Author, key)
        author = Author.query.filter(column == value).first()
        if author:
            break
    if author is None:
        author = Author(full_name=data["full_name"])
        db.session.add(author)
    else:
        if data.get("full_name") and not author.full_name:
            author.full_name = data["full_name"]
    for key in ("orcid", "scopus_id", "elibrary_id", "affiliation", "h_index_scopus", "h_index_openalex"):
        value = data.get(key)
        if value and not getattr(author, key):
            setattr(author, key, value)
    db.session.flush()
    return author


def upsert_publication(data):
    publication = None
    if data.get("openalex_id"):
        publication = Publication.query.filter_by(openalex_id=data["openalex_id"]).first()
    if publication is None and data.get("doi"):
        publication = Publication.query.filter(Publication.doi == data["doi"]).first()
    if publication is None and data.get("scopus_id"):
        publication = Publication.query.filter_by(scopus_id=data["scopus_id"]).first()
    if publication is None and data.get("elibrary_id"):
        publication = Publication.query.filter_by(elibrary_id=data["elibrary_id"]).first()

    created = publication is None
    if created:
        publication = Publication(title=data["title"])
        db.session.add(publication)
    else:
        publication.title = data["title"] or publication.title

    for key in ("year", "doi", "source_name", "pub_type", "cited_by_count", "open_access"):
        value = data.get(key)
        if value is not None:
            setattr(publication, key, value)
    for key in ("openalex_id", "scopus_id", "elibrary_id"):
        value = data.get(key)
        if value and not getattr(publication, key):
            setattr(publication, key, value)
    db.session.flush()

    for position, author_data in enumerate(data.get("authors", []), start=1):
        author = upsert_author(author_data)
        existing = (
            db.session.query(author_publication)
            .filter_by(author_id=author.id, publication_id=publication.id)
            .first()
        )
        if existing is None:
            stmt = author_publication.insert().values(
                author_id=author.id,
                publication_id=publication.id,
                author_position=position,
                corresponding=bool(author_data.get("corresponding")),
            )
            db.session.execute(stmt)
    return publication, created


def run_import(source, params, work_iterator):
    created = updated = 0
    for item in work_iterator:
        _, was_created = upsert_publication(item)
        if was_created:
            created += 1
        else:
            updated += 1
        db.session.commit()
    return created, updated
