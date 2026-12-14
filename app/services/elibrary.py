import csv
import io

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
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t") if sample else csv.excel
        return list(csv.DictReader(io.StringIO(text), dialect=dialect))
    if filename.endswith((".xlsx", ".xls")):
        wb = load_workbook(io.BytesIO(file_storage.read()), read_only=True, data_only=True)
        sheet = wb.active
        rows = sheet.iter_rows(values_only=True)
        header = [str(c or "").strip() for c in next(rows)]
        return [dict(zip(header, row)) for row in rows if any(row)]
    raise ElibraryError("Поддерживаются только файлы CSV и XLSX")


def pick(row, *names):
    for name in names:
        for key in row:
            if key and key.strip().lower() == name.lower():
                value = row[key]
                if value is not None and str(value).strip():
                    return str(value).strip()
    return None


def normalize_row(row):
    title = pick(row, "Название", "Title", "Заглавие", "Название публикации")
    if not title:
        return None
    year_raw = pick(row, "Год", "Year", "Год публикации")
    authors_raw = pick(
        row,
        "Автор(ы)",
        "Авторы",
        "Authors",
        "Первая страница - автор(ы)",
    ) or ""
    author_names = [
        part.strip()
        for part in authors_raw.replace(";", ",").split(",")
        if part.strip()
    ]
    return {
        "elibrary_id": pick(row, "ID", "ИД публикации", "Elibrary ID", "Ринц ID"),
        "title": title,
        "year": int(year_raw[:4]) if year_raw and year_raw[:4].isdigit() else None,
        "doi": pick(row, "DOI"),
        "source_name": pick(row, "Название издания", "Источник", "Source", "Журнал"),
        "pub_type": pick(row, "Тип", "Тип публикации", "Type") or "Не определено",
        "cited_by_count": int(pick(row, "Цитирований", "Цитирования", "Cited by") or 0),
        "authors": [
            {"full_name": name, "elibrary_id": None, "openalex_id": None}
            for name in author_names
        ],
    }
