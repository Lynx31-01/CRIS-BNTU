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


def _config_value(config, name, default=None):
    """Read a setting from either Flask's mapping or the legacy Config class."""
    getter = getattr(config, "get", None)
    if callable(getter):
        return getter(name, default)
    return getattr(config, name, default)


def _headers(config):
    api_key = _config_value(config, "SCOPUS_API_KEY")
    if not api_key or not str(api_key).strip():
        raise ScopusError("Не задан SCOPUS_API_KEY (см. .env)")

    headers = {
        "X-ELS-APIKey": str(api_key).strip(),
        "Accept": "application/json",
    }
    inst_token = _config_value(config, "SCOPUS_INST_TOKEN")
    if inst_token and str(inst_token).strip():
        headers["X-ELS-InstToken"] = str(inst_token).strip()
    return headers


def get_author(author_id, config):
    resp = requests.get(
        f"{API_BASE}/content/author/author_id/{author_id}",
        headers=_headers(config),
        params={"view": "METRICS"},
        timeout=60,
    )
    if resp.status_code in (401, 403):
        raise ScopusError(f"Scopus: ключ отклонён ({resp.status_code})")
    resp.raise_for_status()
    data = resp.json().get("author-retrieval-response", [{}])[0]
    coredata = data.get("coredata", {})
    names = data.get("author-profile", {}).get("preferred-name", {})
    h_index = None
    for entry in data.get("h-index", []) or []:
        h_index = entry.get("$")
    return {
        "scopus_id": author_id,
        "full_name": " ".join(
            filter(None, [names.get("given-name"), names.get("surname")])
        ) or coredata.get("dc:title", "Без имени"),
        "h_index": int(h_index) if h_index else None,
        "affiliation": (coredata.get("affiliation-current") or {}).get("affiliation-name"),
    }


def build_search_query(affil, year_from=None, year_to=None):
    """Build a Scopus query using AF-ID for numeric affiliation identifiers."""
    affiliation = str(affil or "").strip()
    if not affiliation:
        raise ScopusError("Не указан Scopus Affiliation ID или название организации")

    # Scopus distinguishes an Affiliation ID (AF-ID) from affiliation text (AFFIL).
    # AFFIL(60033551) searches for that number as text and usually returns no results.
    if affiliation.isdigit():
        query = f"AF-ID({affiliation})"
    else:
        query = f"AFFIL({affiliation})"

    if year_from is not None and year_to is not None:
        query += f" AND PUBYEAR > {int(year_from) - 1} AND PUBYEAR < {int(year_to) + 1}"
    elif year_from is not None:
        query += f" AND PUBYEAR > {int(year_from) - 1}"
    elif year_to is not None:
        query += f" AND PUBYEAR < {int(year_to) + 1}"

    return query


def search_works(affil, config, year_from=None, year_to=None):
    query = build_search_query(affil, year_from=year_from, year_to=year_to)

    start = 0
    while True:
        resp = requests.get(
            f"{API_BASE}/content/search/scopus",
            headers=_headers(config),
            params={
                "query": query,
                "start": start,
                "count": 25,
                "view": "STANDARD",
                "field": "dc:identifier,dc:title,prism:doi,prism:publicationName,"
                         "prism:coverDate,subtype,subtypeDescription,citedby-count,openaccess",
            },
            timeout=60,
        )
        if resp.status_code == 429:
            raise ScopusError("Scopus: превышена квота запросов (429)")
        if resp.status_code in (401, 403):
            raise ScopusError(
                "Scopus: ключ не авторизован для этого запроса "
                f"({resp.status_code})"
            )
        resp.raise_for_status()
        data = resp.json()
        entries = (data.get("search-results") or {}).get("entry", []) or []
        if not entries:
            return
        for entry in entries:
            if "dc:title" not in entry:
                continue
            yield normalize_entry(entry)
        total = int(data.get("search-results", {}).get("opensearch:totalResults", 0))
        start += 25
        if start >= total:
            return


def normalize_entry(entry):
    cover_date = entry.get("prism:coverDate", "")
    year = int(cover_date[:4]) if cover_date[:4].isdigit() else None
    authors = []
    if isinstance(entry.get("author"), dict):
        entry["author"] = [entry["author"]]
    for a in entry.get("author", []) or []:
        authors.append(
            {
                "scopus_id": (a.get("authid") or "").replace("SCOPUS_ID:", "") or None,
                "full_name": " ".join(filter(None, [a.get("given-name"), a.get("surname")])),
            }
        )
    return {
        "scopus_id": (entry.get("dc:identifier") or "").replace("SCOPUS_ID:", "") or None,
        "doi": entry.get("prism:doi"),
        "title": entry.get("dc:title", "Без названия"),
        "year": year,
        "pub_type": TYPE_MAP.get(entry.get("subtype"), entry.get("subtypeDescription", "Не определено")),
        "cited_by_count": int(entry.get("citedby-count", 0)),
        "open_access": entry.get("openaccess") == "1",
        "source_name": entry.get("prism:publicationName"),
        "authors": authors,
    }
