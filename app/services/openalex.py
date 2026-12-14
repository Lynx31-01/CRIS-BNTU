import requests

API_BASE = "https://api.openalex.org"

WORK_SELECT = ",".join(
    [
        "id", "doi", "title", "display_name", "publication_year",
        "type", "cited_by_count", "open_access", "primary_location",
        "authorships",
    ]
)

TYPE_MAP = {
    "article": "Статья",
    "review": "Обзор",
    "book-chapter": "Глава в книге",
    "book": "Книга",
    "monograph": "Монография",
    "proceedings-article": "Доклад (материалы конференции)",
    "preprint": "Препринт",
    "report": "Отчёт",
    "dataset": "Набор данных",
    "dissertation": "Диссертация",
    "editorial": "Редакционная статья",
    "letter": "Письмо",
}


class OpenAlexError(RuntimeError):
    pass


def _params(mailto="", api_key=None, **extra):
    params = {"per_page": 200, "select": WORK_SELECT}
    if mailto:
        params["mailto"] = mailto
    if api_key:
        params["api_key"] = api_key
    params.update(extra)
    return params


def _get(url, params):
    resp = requests.get(url, params=params, timeout=60)
    if resp.status_code == 429:
        raise OpenAlexError("OpenAlex: превышен лимит запросов (429)")
    if resp.status_code == 403:
        raise OpenAlexError("OpenAlex: доступ запрещён (403)")
    resp.raise_for_status()
    return resp.json()


def get_institution(institution_id):
    data = _get(f"{API_BASE}/institutions/{institution_id}", {})
    return {
        "id": data["id"].rsplit("/", 1)[-1],
        "display_name": data.get("display_name", ""),
        "works_count": data.get("works_count", 0),
    }


def iter_works(institution_id, year_from=None, year_to=None, mailto="", api_key=None):
    filter_parts = [f"institutions.id:{institution_id}"]
    if year_from and year_to:
        filter_parts.append(f"publication_year:{year_from}-{year_to}")
    elif year_from:
        filter_parts.append(f"from_publication_date:{year_from}-01-01")
    elif year_to:
        filter_parts.append(f"to_publication_date:{year_to}-12-31")

    page = 1
    while True:
        params = _params(mailto=mailto, api_key=api_key, filter=",".join(filter_parts), page=page)
        data = _get(f"{API_BASE}/works", params)
        results = data.get("results", [])
        for work in results:
            yield work
        if len(results) < 200 or page >= 100:
            return
        page += 1


def translate_type(work_type):
    return TYPE_MAP.get(work_type, work_type or "Не определено")


def extract_source_name(work):
    location = work.get("primary_location") or {}
    source = location.get("source") or {}
    return source.get("display_name")


def extract_authors(work):
    result = []
    for authorship in work.get("authorships", []):
        author = authorship.get("author") or {}
        openalex_id = (author.get("id") or "").rsplit("/", 1)[-1] or None
        institution = (authorship.get("institutions") or [{}])
        inst_name = institution[0].get("display_name") if institution else None
        result.append(
            {
                "openalex_id": openalex_id,
                "full_name": author.get("display_name", "Без имени"),
                "orcid": (author.get("orcid") or "").replace("https://orcid.org/", "") or None,
                "affiliation": inst_name,
                "corresponding": bool(authorship.get("is_corresponding")),
                "position": authorship.get("author_position") or "",
            }
        )
    return result


def normalize_work(work):
    openalex_id = (work.get("id") or "").rsplit("/", 1)[-1]
    return {
        "openalex_id": openalex_id or None,
        "doi": (work.get("doi") or "").replace("https://doi.org/", "") or None,
        "title": work.get("display_name") or work.get("title") or "Без названия",
        "year": work.get("publication_year"),
        "pub_type": translate_type(work.get("type")),
        "cited_by_count": work.get("cited_by_count", 0),
        "open_access": bool((work.get("open_access") or {}).get("is_oa")),
        "source_name": extract_source_name(work),
        "authors": extract_authors(work),
    }
