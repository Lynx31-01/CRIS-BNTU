import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _as_bool(value, default=False):
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'cris.db'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    ALLOW_REMOTE_ACCESS = _as_bool(os.environ.get("CRIS_ALLOW_REMOTE_ACCESS"), False)

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    WTF_CSRF_ENABLED = True

    OPENALEX_INSTITUTION_ID = os.environ.get("OPENALEX_INSTITUTION_ID", "I45812101")
    OPENALEX_API_KEY = os.environ.get("OPENALEX_API_KEY", "")

    SCOPUS_API_KEY = os.environ.get("SCOPUS_API_KEY", "")
    SCOPUS_INST_TOKEN = os.environ.get("SCOPUS_INST_TOKEN", "")
    SCOPUS_AFFIL_ID = os.environ.get("SCOPUS_AFFIL_ID", "")
    SCOPUS_AFFIL_QUERY = os.environ.get("SCOPUS_AFFIL_QUERY", "")
