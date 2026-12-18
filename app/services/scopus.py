import re

import requests

API_BASE = "https://api.elsevier.com"

TYPE_MAP = {
    "ar": "Статья",
    "cp": "Доклад (материалы конференции)",
    "re": "Обзор",
    "ch": "Глава в книге",
    "bk": "Книга",
    "le": "Письмо",
    "ed": "Редакционная статья",
    "no": "Заметка",
    "sh": "Короткое сообщение",
}


class ScopusError(RuntimeError):
    pass


def _headers(config):
    if not config.SCOPUS_API_KEY:
        raise ScopusError("Не задан SCOPUS_API_KEY (см. .env)")
    headers = {"X-ELS-APIKey": config.SCOPUS_API_KEY, "Accept": "application/json"}
    if config.SCOPUS_INST_TOKEN:
        headers["X-ELS-InstToken"] = config.SCOPUS_INST_TOKEN
    return headers


def build_affiliation_query(affil):
    """Build a Scopus affiliation clause from an ID or a name."""
    value = (affil or "").strip()
    if not value:
        raise ScopusError("Укажите Scopus Affiliation ID или название организации")
    if re.fullmatch(r"\d+", value):
        return f"AF-ID({value})"
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'AFFIL("{escaped}")'


def _to_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _request_page(config, params):
    try:
        response = requests.get(
            f"{API_BASE}/content/search/scopus",
            headers=_headers(config),
            params=params,
            timeout=60,
        )
    except requests.RequestException as exc:
        raise ScopusError(f"Scopus: ошибка сетевого запроса: {exc}") from exc

    if response.status_code == 429:
        retry_after = response.headers.get("Retry-After")
        suffix = f"; повторите через {retry_after} сек." if retry_after else ""
        raise ScopusError(f"Scopus: превышена квота запросов (429){suffix}")
    if response.status_code in (401, 403):
        raise ScopusError(
            "Scopus: ключ не авторизован или у организации нет прав "
            f"на этот запрос ({response.status_code})"
        )
    response.raise_for_status()
    return response.json().get("search-results") or {}


def _iter_cursor(config, query, fields, page_size, first_page):
    results = first_page
    seen_cursors = set()

    while True:
        entries = results.get("entry", []) or []
        for entry in entries:
            if entry.get("dc:title"):
                yield normalize_entry(entry)

        next_cursor = (results.get("cursor") or {}).get("@next")
        if not entries or not next_cursor or next_cursor in seen_cursors:
            return
        seen_cursors.add(next_cursor)

        results = _request_page(
            config,
            {
                "query": query,
                "cursor": next_cursor,
                "count": page_size,
                "field": fields,
            },
        )


def _iter_offset(config, query, fields, page_size, first_page):
    start = 0
    total = _to_int(first_page.get("opensearch:totalResults"), 0)
    results = first_page

    while True:
        entries = results.get("entry", []) or []
        if not entries:
            return

        for entry in entries:
            if entry.get("dc:title"):
                yield normalize_entry(entry)

        start += len(entries)
        if len(entries) < page_size or (total and start >= total):
            return

        results = _request_page(
            config,
            {
                "query": query,
                "start": start,
                "count": page_size,
                "field": fields,
            },
        )


def search_works(affil, config, year_from=None, year_to=None):
    query = build_affiliation_query(affil)
    if year_from and year_to:
        if year_from > year_to:
            raise ScopusError("Год начала не может быть больше года окончания")
        query += f" AND PUBYEAR > {int(year_from) - 1} AND PUBYEAR < {int(year_to) + 1}"
    elif year_from:
        query += f" AND PUBYEAR > {int(year_from) - 1}"
    elif year_to:
        query += f" AND PUBYEAR < {int(year_to) + 1}"

    fields = (
        "dc:identifier,dc:title,prism:doi,prism:publicationName,"
        "prism:coverDate,subtype,subtypeDescription,citedby-count,"
        "openaccess,author"
    )
    page_size = 25

    # Cursor paging is available to subscribers. Some API keys reject the
    # cursor parameter entirely, so retry the first page with start=0 on HTTP 400.
    try:
        first_page = _request_page(
            config,
            {"query": query, "cursor": "*", "count": page_size, "field": fields},
        )
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else None
        if status != 400:
            raise
        first_page = _request_page(
            config,
            {"query": query, "start": 0, "count": page_size, "field": fields},
        )

    if (first_page.get("cursor") or {}).get("@next"):
        yield from _iter_cursor(config, query, fields, page_size, first_page)
    else:
        yield from _iter_offset(config, query, fields, page_size, first_page)


def normalize_entry(entry):
    cover_date = entry.get("prism:coverDate", "")
    year = int(cover_date[:4]) if cover_date[:4].isdigit() else None

    authors = []
    author_entries = entry.get("author") or []
    if isinstance(author_entries, dict):
        author_entries = [author_entries]
    for author in author_entries:
        author_id = (author.get("authid") or "").replace("SCOPUS_ID:", "") or None
        given = author.get("given-name") or author.get("ce:given-name")
        surname = author.get("surname") or author.get("ce:surname")
        full_name = " ".join(filter(None, [given, surname]))
        if not full_name:
            full_name = author.get("authname") or author.get("ce:indexed-name") or "Без имени"
        authors.append({"scopus_id": author_id, "full_name": full_name})

    return {
        "scopus_id": (entry.get("dc:identifier") or "").replace("SCOPUS_ID:", "") or None,
        "doi": entry.get("prism:doi"),
        "title": entry.get("dc:title", "Без названия"),
        "year": year,
        "pub_type": TYPE_MAP.get(
            entry.get("subtype"),
            entry.get("subtypeDescription", "Не определено"),
        ),
        "cited_by_count": _to_int(entry.get("citedby-count"), 0),
        "open_access": str(entry.get("openaccess", "0")) == "1",
        "source_name": entry.get("prism:publicationName"),
        "authors": authors,
    }
