import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app  # noqa: E402
from app.services import openalex  # noqa: E402


def make_client(tmp_path, monkeypatch):
    class TestConfig:
        SECRET_KEY = "cris-interface-tests"
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'test.db'}"
        SQLALCHEMY_TRACK_MODIFICATIONS = False
        TESTING = True
        OPENALEX_INSTITUTION_ID = "I45812101"
        OPENALEX_MAILTO = ""
        OPENALEX_API_KEY = ""
        SCOPUS_API_KEY = ""
        SCOPUS_INST_TOKEN = ""
        SCOPUS_AFFIL_ID = ""
        SCOPUS_AFFIL_QUERY = ""

    app = create_app(TestConfig)
    return app.test_client()


def test_pages_render(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    for url in ["/", "/publications", "/authors", "/reports", "/import"]:
        resp = client.get(url)
        assert resp.status_code == 200, url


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
            }
        ],
    }
    data = openalex.normalize_work(work)
    assert data["openalex_id"] == "W123"
    assert data["doi"] == "10.1000/xyz"
    assert data["pub_type"] == "Статья"
    assert data["open_access"] is True
    assert data["authors"][0]["orcid"] == "0000-0001-0002-0003"


def test_elibrary_import(tmp_path, monkeypatch):
    from app.services.sync import run_import

    client = make_client(tmp_path, monkeypatch)
    app = client.application

    def fake_iterator():
        yield {
            "title": "Публикация из РИНЦ",
            "year": 2024,
            "pub_type": "Статья",
            "cited_by_count": 0,
            "authors": [{"full_name": "Петров П. П."}],
        }

    with app.app_context():
        created, updated = run_import("РИНЦ", "test", fake_iterator())
    assert created == 1

    resp = client.get("/publications?q=РИНЦ")
    assert resp.status_code == 200
    assert "Публикация из РИНЦ".encode() in resp.data


def test_scopus_normalize_entry():
    from app.services.scopus import normalize_entry

    entry = {
        "dc:identifier": "SCOPUS_ID:8500001",
        "dc:title": "Scopus paper",
        "prism:doi": "10.1016/j.softx.2019.100263",
        "prism:coverDate": "2019-06-01",
        "subtype": "ar",
        "citedby-count": "12",
        "openaccess": "1",
        "prism:publicationName": "SoftwareX",
        "author": [{"authid": "SCOPUS_ID:5719", "given-name": "A", "surname": "B"}],
    }
    data = normalize_entry(entry)
    assert data["scopus_id"] == "8500001"
    assert data["year"] == 2019
    assert data["pub_type"] == "Статья"
    assert data["authors"][0]["scopus_id"] == "5719"


def test_import_center_contains_working_form_targets(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    response = client.get("/import")

    assert response.status_code == 200
    assert b'action="/import/openalex"' in response.data
    assert b'action="/import/scopus"' in response.data
    assert b'action="/import/elibrary"' in response.data
    assert b'accept=".csv,.xlsx"' in response.data
    assert b'Web of Science' in response.data


def test_scopus_import_from_ui_uses_service_and_records_run(tmp_path, monkeypatch):
    from app.models import ImportRun, Publication
    from app.routes import importers

    client = make_client(tmp_path, monkeypatch)
    client.application.config["SCOPUS_API_KEY"] = "test-key"
    client.application.config["SCOPUS_AFFIL_ID"] = "60033551"

    payload = {
        "search-results": {
            "entry": [
                {
                    "dc:identifier": "SCOPUS_ID:85123456789",
                    "dc:title": "UI Scopus test publication",
                    "prism:doi": "10.1000/ui-scopus-test",
                    "prism:coverDate": "2024-01-01",
                    "subtype": "ar",
                    "citedby-count": "3",
                    "openaccess": "1",
                    "prism:publicationName": "Test Journal",
                    "author": {
                        "authid": "SCOPUS_ID:12345",
                        "given-name": "Test",
                        "surname": "Author",
                    },
                }
            ],
            "opensearch:totalResults": "1",
        }
    }

    class FakeResponse:
        status_code = 200

        def json(self):
            return payload

        def raise_for_status(self):
            return None

    calls = []

    def fake_get(url, **kwargs):
        calls.append({"url": url, **kwargs})
        return FakeResponse()

    monkeypatch.setattr(importers.scopus.requests, "get", fake_get)

    response = client.post("/import/scopus", data={}, follow_redirects=True)

    assert response.status_code == 200
    assert "Scopus: добавлено 1, обновлено 0".encode() in response.data
    assert calls[0]["headers"]["X-ELS-APIKey"] == "test-key"
    assert calls[0]["params"]["query"] == "AF-ID(60033551)"

    with client.application.app_context():
        assert Publication.query.filter_by(title="UI Scopus test publication").count() == 1
        run = ImportRun.query.filter_by(source="Scopus").one()
        assert run.status == "ok"
        assert run.created_count == 1


def test_elibrary_import_from_ui_accepts_csv_and_records_run(tmp_path, monkeypatch):
    import io

    from app.models import ImportRun, Publication

    client = make_client(tmp_path, monkeypatch)
    csv_data = "\n".join(
        [
            "ID;Название;Год;DOI;Авторы;Цитирований;Название издания",
            "RINC-001;UI RINC test publication;2025;10.1000/ui-rinc-test;Иванов И.И.;1 234;Тестовый журнал",
        ]
    )

    response = client.post(
        "/import/elibrary",
        data={
            "file": (
                io.BytesIO(csv_data.encode("utf-8")),
                "rinc-export.csv",
            )
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "добавлено 1".encode() in response.data

    with client.application.app_context():
        publication = Publication.query.filter_by(
            title="UI RINC test publication"
        ).one()
        assert publication.cited_by_count == 1234
        run = ImportRun.query.filter_by(source="РИНЦ / eLibrary").one()
        assert run.status == "ok"
        assert run.created_count == 1


def test_import_ui_rejects_invalid_year_range_without_server_error(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    response = client.post(
        "/import/scopus",
        data={"affil": "60071488", "year_from": "2025", "year_to": "2020"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "Начальный год не может быть больше конечного года".encode() in response.data


def test_scopus_headers_accept_flask_mapping_and_legacy_config():
    from app.services.scopus import _headers

    class LegacyConfig:
        SCOPUS_API_KEY = "legacy-key"
        SCOPUS_INST_TOKEN = "legacy-token"

    mapping_headers = _headers(
        {"SCOPUS_API_KEY": "mapping-key", "SCOPUS_INST_TOKEN": "mapping-token"}
    )
    legacy_headers = _headers(LegacyConfig)

    assert mapping_headers["X-ELS-APIKey"] == "mapping-key"
    assert mapping_headers["X-ELS-InstToken"] == "mapping-token"
    assert legacy_headers["X-ELS-APIKey"] == "legacy-key"
    assert legacy_headers["X-ELS-InstToken"] == "legacy-token"



def test_scopus_query_uses_afid_for_numeric_ids_and_affil_for_names():
    from app.services.scopus import build_search_query

    assert build_search_query("60033551") == "AF-ID(60033551)"
    assert build_search_query(
        "60033551", year_from=1900, year_to=2026
    ) == "AF-ID(60033551) AND PUBYEAR > 1899 AND PUBYEAR < 2027"
    assert build_search_query(
        "Belarusian National Technical University"
    ) == "AFFIL(Belarusian National Technical University)"
