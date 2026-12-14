import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.services import openalex, scopus
from app.services.sync import run_import


def main():
    parser = argparse.ArgumentParser(description="Импорт публикаций БНТУ в CRIS")
    sub = parser.add_subparsers(dest="source", required=True)

    p_oa = sub.add_parser("openalex", help="Импорт из OpenAlex")
    p_oa.add_argument("--institution", default=None, help="OpenAlex ID (по умолчанию из .env)")
    p_oa.add_argument("--from", dest="year_from", type=int, default=None)
    p_oa.add_argument("--to", dest="year_to", type=int, default=None)

    p_sc = sub.add_parser("scopus", help="Импорт из Scopus")
    p_sc.add_argument("--affil", default=None, help="ID или название организации (по умолчанию из .env)")
    p_sc.add_argument("--from", dest="year_from", type=int, default=None)
    p_sc.add_argument("--to", dest="year_to", type=int, default=None)

    args = parser.parse_args()
    app = create_app()

    with app.app_context():
        from config import Config

        if args.source == "openalex":
            institution_id = args.institution or Config.OPENALEX_INSTITUTION_ID
            info = openalex.get_institution(institution_id)
            works = map(
                openalex.normalize_work,
                openalex.iter_works(
                    info["id"],
                    year_from=args.year_from,
                    year_to=args.year_to,
                    mailto=Config.OPENALEX_MAILTO or None,
                    api_key=Config.OPENALEX_API_KEY or None,
                ),
            )
            created, updated = run_import("OpenAlex", f"institution={institution_id}", works)
            print(f"OpenAlex ({info['display_name']}): добавлено {created}, обновлено {updated}")
        else:
            affil = args.affil or Config.SCOPUS_AFFIL_QUERY or Config.SCOPUS_AFFIL_ID
            if not affil:
                sys.exit("Укажите --affil или SCOPUS_AFFIL_QUERY в .env")
            works = scopus.search_works(
                affil, Config, year_from=args.year_from, year_to=args.year_to
            )
            created, updated = run_import("Scopus", f"affil={affil}", works)
            print(f"Scopus: добавлено {created}, обновлено {updated}")


if __name__ == "__main__":
    main()
