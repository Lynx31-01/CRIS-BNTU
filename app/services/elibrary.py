import csv
import io
import re

from openpyxl import load_workbook


class ElibraryError(RuntimeError):
    pass


def read_rows(file_storage):
    filename = (file_storage.filename or "").lower()

    if filename.endswith(".csv"):
        raw = file_storage.read()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1251", errors="replace")

        sample = text[:2048]
        try:
            dialect = (
                csv.Sniffer().sniff(sample, delimiters=",;\t")
                if sample.strip()
                else csv.excel
            )
        except csv.Error:
            dialect = csv.excel

        return list(csv.DictReader(io.StringIO(text), dialect=dialect))

    if filename.endswith(".xlsx"):
        try:
            workbook = load_workbook(
                io.BytesIO(file_storage.read()),
                read_only=True,
                data_only=True,
            )
        except Exception as exc:
            raise ElibraryError(f"Не удалось открыть XLSX-файл: {exc}") from exc

        try:
            rows = workbook.active.iter_rows(values_only=True)
            header_row = next(rows, None)
            if not header_row:
                return []

            headers = [str(cell or "").strip() for cell in header_row]
            if not any(headers):
                raise ElibraryError("В первой строке XLSX не найдены заголовки столбцов.")

            return [
                dict(zip(headers, row))
                for row in rows
                if any(value is not None and str(value).strip() for value in row)
            ]
        finally:
            workbook.close()

    if filename.endswith(".xls"):
        raise ElibraryError(
            "Формат XLS не поддерживается. Откройте файл в Excel "
            "и сохраните его как XLSX или CSV."
        )

    raise ElibraryError("Поддерживаются только файлы CSV и XLSX.")


def pick(row, *names):
    wanted = {name.casefold() for name in names}
    for key, value in row.items():
        if key and str(key).strip().casefold() in wanted:
            if value is not None and str(value).strip():
                return str(value).strip()
    return None


def _to_int(value, default=0):
    if value is None:
        return default

    cleaned = re.sub(r"[\s\u00a0,]", "", str(value))
    try:
        return int(float(cleaned))
    except (TypeError, ValueError):
        return default


def _split_authors(value):
    # A semicolon/newline is a safer separator than a comma:
    # some exports use "Surname, Name" inside one author's name.
    return [
        name.strip()
        for name in re.split(r"[;\r\n]+", value or "")
        if name.strip()
    ]


def normalize_row(row):
    title = pick(row, "Название", "Title", "Заглавие", "Название публикации")
    if not title:
        return None

    year_raw = pick(row, "Год", "Year", "Год публикации")
    year_match = re.match(r"^\s*(\d{4})", year_raw or "")
    authors_raw = pick(
        row,
        "Автор(ы)",
        "Авторы",
        "Authors",
        "Первая страница - автор(ы)",
    ) or ""

    return {
        "elibrary_id": pick(row, "ID", "ИД публикации", "Elibrary ID", "Ринц ID"),
        "title": title,
        "year": int(year_match.group(1)) if year_match else None,
        "doi": pick(row, "DOI"),
        "source_name": pick(row, "Название издания", "Источник", "Source", "Журнал"),
        "pub_type": pick(row, "Тип", "Тип публикации", "Type") or "Не определено",
        "cited_by_count": _to_int(
            pick(row, "Цитирований", "Цитирования", "Cited by"),
            default=0,
        ),
        "authors": [
            {"full_name": name}
            for name in _split_authors(authors_raw)
        ],
    }
