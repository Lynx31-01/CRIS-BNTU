import requests

API_BASE = "https://api.openalex.org"
PAGE_SIZE = 100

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


def _params(api_key=None, **extra):
    params = {"per_page": PAGE_SIZE, "select": WORK_SELECT}
    if api_key:
        params["api_key"] = api_key
    params.update(extra)
    return params


def _get(url, params):
    try:
        resp = requests.get(url, params=params, timeout=60)
    except requests.RequestException as exc:
        raise OpenAlexError(f"OpenAlex: ошибка сетевого запроса: {exc}") from exc

    if resp.status_code == 429:
        retry_after = resp.headers.get("Retry-After")
        reset = resp.headers.get("X-RateLimit-Reset")
        suffix = f"; повторите после {retry_after}" if retry_after else ""
        if reset:
            suffix += f"; сброс лимита: {reset}"
        raise OpenAlexError(f"OpenAlex: исчерпан дневной или секундный лимит (429){suffix}")
    if resp.status_code == 403:
        raise OpenAlexError("OpenAlex: доступ запрещён (403)")
    resp.raise_for_status()
    return resp.json()


def get_institution(institution_id, api_key=None):
    params = {"api_key": api_key} if api_key else {}
    data = _get(f"{API_BASE}/institutions/{institution_id}", params)
    return {
        "id": data["id"].rsplit("/", 1)[-1],
        "display_name": data.get("display_name", ""),
        "works_count": data.get("works_count", 0),
    }


def iter_works(institution_id, year_from=None, year_to=None, api_key=None):
    filter_parts = [f"authorships.institutions.id:{institution_id}"]
    if year_from and year_to:
        if year_from > year_to:
            raise OpenAlexError("Год начала не может быть больше года окончания")
        filter_parts.append(f"publication_year:{year_from}-{year_to}")
    elif year_from:
        filter_parts.append(f"from_publication_date:{year_from}-01-01")
    elif year_to:
        filter_parts.append(f"to_publication_date:{year_to}-12-31")

    filters = ",".join(filter_parts)
    seen_ids = set()

    if api_key:
        cursor = "*"
        while cursor:
            params = _params(
                api_key=api_key,
                filter=filters,
                sort="publication_date:desc",
                cursor=cursor,
            )
            data = _get(f"{API_BASE}/works", params)
            results = data.get("results", [])
            for work in results:
                work_id = work.get("id")
                if work_id and work_id in seen_ids:
                    continue
                if work_id:
                    seen_ids.add(work_id)
                yield work

            next_cursor = (data.get("meta") or {}).get("next_cursor")
            if not results or not next_cursor or next_cursor == cursor:
                return
            cursor = next_cursor
        return

    # No-key access is intentionally limited to one page for trial use.
    # A free API key is needed for complete exports and cursor pagination.
    params = _params(
        filter=filters,
        sort="publication_date:desc",
        page=1,
    )
    data = _get(f"{API_BASE}/works", params)
    results = data.get("results", [])
    total_count = (data.get("meta") or {}).get("count")

    if total_count is not None and int(total_count) > len(results):
        raise OpenAlexError(
            "Для полной выгрузки этой организации нужен бесплатный "
            "OPENALEX_API_KEY в .env. Без ключа доступен только пробный запрос "
            "первой страницы (до 100 записей)."
        )
    if len(results) >= PAGE_SIZE and total_count is None:
        raise OpenAlexError(
            "OpenAlex вернул полную страницу без общего количества. "
            "Чтобы не пропустить записи, добавьте бесплатный OPENALEX_API_KEY в .env."
        )

    yield from results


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
        institutions = authorship.get("institutions") or []
        inst_name = institutions[0].get("display_name") if institutions else None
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
