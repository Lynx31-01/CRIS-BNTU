import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'cris.db'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    OPENALEX_INSTITUTION_ID = os.environ.get("OPENALEX_INSTITUTION_ID", "I45812101")
    OPENALEX_MAILTO = os.environ.get("OPENALEX_MAILTO", "")
    OPENALEX_API_KEY = os.environ.get("OPENALEX_API_KEY", "")

    SCOPUS_API_KEY = os.environ.get("SCOPUS_API_KEY", "")
    SCOPUS_INST_TOKEN = os.environ.get("SCOPUS_INST_TOKEN", "")
    SCOPUS_AFFIL_ID = os.environ.get("SCOPUS_AFFIL_ID", "")
    SCOPUS_AFFIL_QUERY = os.environ.get("SCOPUS_AFFIL_QUERY", "")
