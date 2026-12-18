import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app, db
from app.services import openalex
from app.services.elibrary import normalize_row
from app.services.scopus import build_affiliation_query, normalize_entry
from app.services.sync import normalize_doi, run_import
from app.models import Author, Publication, PublicationSourceRecord


def make_app(tmp_path):
    class TestConfig:
        SECRET_KEY = "test-secret"
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'test.db'}"
        SQLALCHEMY_TRACK_MODIFICATIONS = False
        SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
        TESTING = True
        WTF_CSRF_ENABLED = False
        ALLOW_REMOTE_ACCESS = False
        MAX_CONTENT_LENGTH = 16 * 1024 * 1024
        OPENALEX_INSTITUTION_ID = "I45812101"
        OPENALEX_MAILTO = ""
        OPENALEX_API_KEY = ""
        SCOPUS_API_KEY = ""
        SCOPUS_INST_TOKEN = ""
        SCOPUS_AFFIL_ID = ""
        SCOPUS_AFFIL_QUERY = ""

    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
    return app


def test_pages_and_health(tmp_path):
    app = make_app(tmp_path)
    client = app.test_client()

    for url in ["/", "/publications", "/authors", "/reports", "/import", "/health"]:
        response = client.get(url)
        assert response.status_code == 200, url

    assert client.get(
        "/health",
        environ_base={"REMOTE_ADDR": "192.0.2.10"},
    ).status_code == 403


def test_openalex_normalize():
    work = {
        "id": "https://openalex.org/W123",
        "doi": "https://doi.org/10.1000/xyz",
        "display_name": "Test paper",
        "publication_year": 2023,
        "type": "article",
        "cited_by_count": 5,
        "open_access": {"is_oa": True},
        "primary_location": {"source": {"display_name": "Journal of Tests"}},
        "authorships": [
            {
                "author": {
                    "id": "https://openalex.org/A1",
                    "display_name": "Ivanov I.",
                    "orcid": "https://orcid.org/0000-0001-0002-0003",
                },
                "institutions": [{"display_name": "BNTU"}],
                "is_corresponding": True,
                "author_position": "first",
            }
        ],
    }

    data = openalex.normalize_work(work)
    assert data["openalex_id"] == "W123"
    assert data["doi"] == "10.1000/xyz"
    assert data["pub_type"] == "Статья"
    assert data["open_access"] is True
    assert data["authors"][0]["orcid"] == "0000-0001-0002-0003"
    assert openalex.PAGE_SIZE == 100


def test_doi_normalization():
    assert normalize_doi(" https://doi.org/10.1000/ABC. ") == "10.1000/abc"
    assert normalize_doi("DOI:10.1000/ABC") == "10.1000/abc"
    assert normalize_doi("") is None


def test_cross_source_deduplication_and_metrics(tmp_path):
    app = make_app(tmp_path)

    openalex_record = {
        "openalex_id": "W111",
        "doi": "https://doi.org/10.5555/CRIS.001",
        "title": "One paper",
        "year": 2024,
        "pub_type": "Статья",
        "cited_by_count": 17,
        "authors": [
            {
                "openalex_id": "A111",
                "orcid": "0000-0001-2345-6789",
                "full_name": "Ivanov Ivan",
            }
        ],
    }
    scopus_record = {
        "scopus_id": "85123456789",
        "doi": "10.5555/cris.001",
        "title": "One paper",
        "year": 2024,
        "pub_type": "Статья",
        "cited_by_count": 4,
        "authors": [
            {
                "scopus_id": "57200123456",
                "orcid": "0000-0001-2345-6789",
                "full_name": "Ivanov Ivan",
            }
        ],
    }

    with app.app_context():
        created, updated = run_import("OpenAlex", "test", [openalex_record], batch_size=1)
        assert (created, updated) == (1, 0)

        created, updated = run_import("Scopus", "test", [scopus_record], batch_size=1)
        assert (created, updated) == (0, 1)

        assert Publication.query.count() == 1
        assert Author.query.count() == 1

        publication = Publication.query.one()
        assert publication.doi == "10.5555/cris.001"
        assert publication.cited_by_count == 17
        assert publication.authors[0].scopus_id == "57200123456"

        metrics = {
            item.source: item.cited_by_count
            for item in PublicationSourceRecord.query.all()
        }
        assert metrics == {"openalex": 17, "scopus": 4}

        # Reimporting the same Scopus row updates its source record, not the
        # publication count or the number of author-publication links.
        scopus_record["cited_by_count"] = 6
        created, updated = run_import("Scopus", "again", [scopus_record], batch_size=1)
        assert (created, updated) == (0, 1)
        assert Publication.query.count() == 1
        assert PublicationSourceRecord.query.count() == 2
        assert publication.cited_by_count == 17
        assert PublicationSourceRecord.query.filter_by(source="scopus").one().cited_by_count == 6


def test_elibrary_normalization():
    data = normalize_row(
        {
            "Название": "Статья из РИНЦ",
            "Год": "2022",
            "DOI": "10.7777/example",
            "Авторы": "Иванов И.И.; Петров П.П.",
            "Цитирований": "1 245",
            "Название издания": "Журнал",
        }
    )
    assert data["year"] == 2022
    assert data["cited_by_count"] == 1245
    assert [author["full_name"] for author in data["authors"]] == [
        "Иванов И.И.",
        "Петров П.П.",
    ]


def test_scopus_normalize_and_affiliation_query():
    entry = {
        "dc:identifier": "SCOPUS_ID:8500001",
        "dc:title": "Scopus paper",
        "prism:doi": "10.1016/j.softx.2019.100263",
        "prism:coverDate": "2019-06-01",
        "subtype": "ar",
        "citedby-count": "12",
        "openaccess": "1",
        "prism:publicationName": "SoftwareX",
        "author": [
            {
                "authid": "SCOPUS_ID:5719",
                "given-name": "A",
                "surname": "B",
            }
        ],
    }

    data = normalize_entry(entry)
    assert data["scopus_id"] == "8500001"
    assert data["year"] == 2019
    assert data["pub_type"] == "Статья"
    assert data["authors"][0]["scopus_id"] == "5719"
    assert build_affiliation_query("60071488") == "AF-ID(60071488)"
    assert build_affiliation_query("Belarusian National Technical University") == (
        'AFFIL("Belarusian National Technical University")'
    )


def test_scopus_cursor_pagination(monkeypatch):
    from app.services import scopus

    class DummyConfig:
        SCOPUS_API_KEY = "test-key"
        SCOPUS_INST_TOKEN = ""

    entry = {
        "dc:identifier": "SCOPUS_ID:12345",
        "dc:title": "Cursor test",
        "prism:coverDate": "2024-01-01",
    }
    calls = []

    def fake_request_page(config, params):
        calls.append(params)
        if params.get("cursor") == "*":
            return {"entry": [entry], "cursor": {"@next": "NEXT"}}
        if params.get("cursor") == "NEXT":
            return {"entry": [], "cursor": {}}
        raise AssertionError(f"Unexpected parameters: {params}")

    monkeypatch.setattr(scopus, "_request_page", fake_request_page)
    records = list(scopus.search_works("60071488", DummyConfig()))
    assert len(records) == 1
    assert records[0]["scopus_id"] == "12345"
    assert [call.get("cursor") for call in calls] == ["*", "NEXT"]


def test_scopus_falls_back_when_cursor_is_not_supported(monkeypatch):
    import requests
    from app.services import scopus

    class DummyConfig:
        SCOPUS_API_KEY = "test-key"
        SCOPUS_INST_TOKEN = ""

    entry = {
        "dc:identifier": "SCOPUS_ID:54321",
        "dc:title": "Offset test",
        "prism:coverDate": "2023-06-01",
    }
    calls = []

    def fake_request_page(config, params):
        calls.append(params)
        if "cursor" in params:
            response = requests.Response()
            response.status_code = 400
            raise requests.HTTPError("Cursor not available", response=response)
        assert params.get("start") == 0
        return {"entry": [entry], "opensearch:totalResults": "1"}

    monkeypatch.setattr(scopus, "_request_page", fake_request_page)
    records = list(scopus.search_works("60071488", DummyConfig()))
    assert len(records) == 1
    assert records[0]["scopus_id"] == "54321"
    assert "cursor" in calls[0]
    assert calls[1]["start"] == 0


def test_alembic_migrations_create_schema(tmp_path):
    class MigrationConfig:
        SECRET_KEY = "migration-test-secret"
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'migration.db'}"
        SQLALCHEMY_TRACK_MODIFICATIONS = False
        SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
        TESTING = True
        WTF_CSRF_ENABLED = False
        ALLOW_REMOTE_ACCESS = False
        MAX_CONTENT_LENGTH = 16 * 1024 * 1024
        OPENALEX_INSTITUTION_ID = "I45812101"
        OPENALEX_MAILTO = ""
        OPENALEX_API_KEY = ""
        SCOPUS_API_KEY = ""
        SCOPUS_INST_TOKEN = ""
        SCOPUS_AFFIL_ID = ""
        SCOPUS_AFFIL_QUERY = ""

    app = create_app(MigrationConfig)
    result = app.test_cli_runner().invoke(args=["db", "upgrade"])
    assert result.exit_code == 0, result.output

    with app.app_context():
        from sqlalchemy import inspect

        tables = set(inspect(db.engine).get_table_names())
        assert {
            "authors",
            "publications",
            "author_publication",
            "import_runs",
            "publication_source_records",
            "alembic_version",
        }.issubset(tables)


def test_openalex_cursor_uses_institution_authorship_filter(monkeypatch):
    first = {
        "id": "https://openalex.org/W1",
        "display_name": "First work",
    }
    second = {
        "id": "https://openalex.org/W2",
        "display_name": "Second work",
    }
    calls = []

    def fake_get(url, params):
        calls.append(params)
        if params["cursor"] == "*":
            return {"results": [first], "meta": {"next_cursor": "NEXT"}}
        assert params["cursor"] == "NEXT"
        return {"results": [second], "meta": {"next_cursor": None}}

    monkeypatch.setattr(openalex, "_get", fake_get)
    records = list(openalex.iter_works("I12345", api_key="test-key"))

    assert [record["id"] for record in records] == [
        "https://openalex.org/W1",
        "https://openalex.org/W2",
    ]
    assert calls[0]["filter"] == "authorships.institutions.id:I12345"
    assert calls[0]["api_key"] == "test-key"
    assert calls[0]["per_page"] == 100


def test_openalex_keyless_request_refuses_partial_export(monkeypatch):
    monkeypatch.setattr(
        openalex,
        "_get",
        lambda url, params: {
            "results": [{"id": "https://openalex.org/W1"}],
            "meta": {"count": 150},
        },
    )

    try:
        list(openalex.iter_works("I12345"))
    except openalex.OpenAlexError as exc:
        assert "OPENALEX_API_KEY" in str(exc)
    else:
        raise AssertionError("Keyless import must not silently truncate the dataset")
