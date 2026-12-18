import re
from datetime import datetime, timezone

from .. import db
from ..models import Author, Publication, PublicationSourceRecord, author_publication

SOURCE_ID_FIELDS = {
    "openalex": "openalex_id",
    "scopus": "scopus_id",
    "elibrary": "elibrary_id",
    "wos": "wos_id",
}

SOURCE_URLS = {
    "openalex": "https://openalex.org/{id}",
    "scopus": "https://www.scopus.com/record/display.uri?eid={id}",
}


def normalize_doi(value):
    """Return a stable DOI form suitable for cross-source matching."""
    if not value:
        return None
    doi = str(value).strip()
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi, flags=re.IGNORECASE)
    doi = re.sub(r"^doi:\s*", "", doi, flags=re.IGNORECASE)
    doi = doi.strip().rstrip(".,;")
    return doi.casefold() or None


def _source_key(source):
    value = (source or "").strip().casefold()
    aliases = {
        "openalex": "openalex",
        "scopus": "scopus",
        "ринц": "elibrary",
        "elibrary": "elibrary",
        "e-library": "elibrary",
        "web of science": "wos",
        "wos": "wos",
    }
    return aliases.get(value, value)


def _source_identifier(data, source):
    field = SOURCE_ID_FIELDS.get(source)
    value = data.get(field) if field else None
    if value:
        return str(value).strip(), "source_id"
    doi = normalize_doi(data.get("doi"))
    if doi:
        return doi, "doi"
    return None, None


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
        author = Author(full_name=data.get("full_name") or "Без имени")
        db.session.add(author)
    elif data.get("full_name") and (
        not author.full_name or author.full_name == "Без имени"
    ):
        author.full_name = data["full_name"]

    for key in (
        "orcid",
        "scopus_id",
        "elibrary_id",
        "affiliation",
        "h_index_scopus",
        "h_index_openalex",
    ):
        value = data.get(key)
        if value and not getattr(author, key):
            setattr(author, key, value)

    db.session.flush()
    return author


def _find_publication(data, source, external_id):
    if source and external_id:
        record = PublicationSourceRecord.query.filter_by(
            source=source,
            external_id=external_id,
        ).first()
        if record:
            return record.publication

    for key in ("openalex_id", "scopus_id", "elibrary_id"):
        value = data.get(key)
        if value:
            publication = Publication.query.filter(
                getattr(Publication, key) == value
            ).first()
            if publication:
                return publication

    doi = normalize_doi(data.get("doi"))
    if doi:
        return Publication.query.filter(db.func.lower(Publication.doi) == doi).first()
    return None


def _save_source_record(publication, data, source, external_id, identifier_type):
    if not source or not external_id:
        return

    record = PublicationSourceRecord.query.filter_by(
        source=source,
        external_id=external_id,
    ).first()

    if record is None:
        record = PublicationSourceRecord(
            publication=publication,
            source=source,
            external_id=external_id,
            identifier_type=identifier_type,
        )
        db.session.add(record)
    else:
        record.publication = publication
        record.identifier_type = identifier_type

    if data.get("cited_by_count") is not None:
        record.cited_by_count = int(data["cited_by_count"])

    if source in SOURCE_URLS and identifier_type == "source_id":
        record.source_url = SOURCE_URLS[source].format(id=external_id)

    record.raw_data = {
        key: data.get(key)
        for key in (
            "title",
            "year",
            "doi",
            "source_name",
            "pub_type",
            "cited_by_count",
            "open_access",
        )
        if data.get(key) is not None
    }
    record.last_seen_at = datetime.now(timezone.utc)


def upsert_publication(data, source=None):
    source_key = _source_key(source)
    external_id, identifier_type = _source_identifier(data, source_key)
    publication = _find_publication(data, source_key, external_id)
    created = publication is None

    if created:
        publication = Publication(title=data.get("title") or "Без названия")
        db.session.add(publication)
    elif data.get("title") and (
        not publication.title or publication.title == "Без названия"
    ):
        publication.title = data["title"]

    normalized_doi = normalize_doi(data.get("doi"))
    if normalized_doi and not publication.doi:
        publication.doi = normalized_doi

    # Provider-specific values stay in source_records rather than overwriting each other.
    for key in ("year", "source_name", "pub_type"):
        value = data.get(key)
        current = getattr(publication, key)
        if value is not None and (
            current is None or (key == "pub_type" and current == "Не определено")
        ):
            setattr(publication, key, value)

    if data.get("open_access") is True:
        publication.open_access = True

    for key in ("openalex_id", "scopus_id", "elibrary_id"):
        value = data.get(key)
        if value and not getattr(publication, key):
            setattr(publication, key, value)

    # Legacy summary: maximum provider count for one work, never a sum of provider counts.
    if data.get("cited_by_count") is not None:
        current = publication.cited_by_count or 0
        publication.cited_by_count = max(current, int(data["cited_by_count"]))

    db.session.flush()
    _save_source_record(
        publication,
        data,
        source_key,
        external_id,
        identifier_type,
    )

    for position, author_data in enumerate(data.get("authors", []), start=1):
        author = upsert_author(author_data)
        association = db.session.execute(
            db.select(author_publication).where(
                author_publication.c.author_id == author.id,
                author_publication.c.publication_id == publication.id,
            )
        ).first()

        values = {
            "author_position": position,
            "corresponding": bool(author_data.get("corresponding")),
        }
        if association is None:
            db.session.execute(
                author_publication.insert().values(
                    author_id=author.id,
                    publication_id=publication.id,
                    **values,
                )
            )
        else:
            db.session.execute(
                author_publication.update()
                .where(
                    author_publication.c.author_id == author.id,
                    author_publication.c.publication_id == publication.id,
                )
                .values(**values)
            )

    return publication, created


def run_import(source, params, work_iterator, batch_size=100, progress_callback=None):
    """Upsert normalized records and optionally persist progress after each batch."""
    if batch_size < 1:
        raise ValueError("batch_size must be a positive integer")

    created = updated = processed = 0
    source_key = _source_key(source)

    for item in work_iterator:
        _, was_created = upsert_publication(item, source=source_key)
        if was_created:
            created += 1
        else:
            updated += 1

        processed += 1
        if processed % batch_size == 0:
            db.session.commit()
            if progress_callback:
                progress_callback(created, updated)

    db.session.commit()
    if progress_callback:
        progress_callback(created, updated)
    return created, updated
