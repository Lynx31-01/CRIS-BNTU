import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app  # noqa: E402
from app.services import openalex  # noqa: E402


def make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    app = create_app()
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

    app = create_app()
    client = app.test_client()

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
