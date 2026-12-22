"""Import and conservative matching helpers for the BNTU staff register."""
from datetime import datetime, timezone
import hashlib
import re
import unicodedata

from striprtf.striprtf import rtf_to_text

from ..models import Author, FacultyStaff, db


STAFF_LINE_RE = re.compile(r"^\s*(\d+)\s*\.\s*(.*?)\s{2,}(.*?)\s*$")
FACULTY_RE = re.compile(r"^Факультет\s+(.+)$", re.IGNORECASE)
DEPARTMENT_RE = re.compile(r"^Кафедра\s+(.+)$", re.IGNORECASE)
PAGE_RE = re.compile(r"^\d{1,3}$")


def normalize_person_name(value):
    """Normalize a name for conservative exact matching, without guessing initials."""
    value = unicodedata.normalize("NFKC", value or "").casefold().replace("ё", "е")
    value = re.sub(r"[^0-9a-zа-я]+", " ", value, flags=re.IGNORECASE)
    return " ".join(value.split())


def faculty_abbreviation(value):
    """Create a readable provisional abbreviation from a faculty title."""
    words = re.findall(r"[А-ЯЁA-Zа-яёa-z][А-ЯЁа-яёA-Za-z-]*", value or "")
    words = [word for word in words if word.casefold() not in {"факультет"}]
    return "".join(word[0].upper() for word in words)[:32] or "ВФ"


def _active_on_reference_date(position, reference_date=date(2026, 10, 1)):
    """Interpret explicit employment dates as of the staff-list reference date."""
    value = (position or "").casefold()
    fired = re.search(r"уволен(?:а)?\\s*(\\d{2}\\.\\d{2}\\.\\d{4})?", value)
    if fired:
        if not fired.group(1):
            return False
        return datetime.strptime(fired.group(1), "%d.%m.%Y").date() > reference_date
    starts = re.search(r"\\bс\\s+(\\d{2}\\.\\d{2}\\.\\d{4})", value)
    if starts and datetime.strptime(starts.group(1), "%d.%m.%Y").date() > reference_date:
        return False
    ends = re.search(r"\\bпо\\s+(\\d{2}\\.\\d{2}\\.\\d{4})", value)
    if ends and datetime.strptime(ends.group(1), "%d.%m.%Y").date() < reference_date:
        return False
    return True


def parse_staff_text(text, source_list="01.10.2026"):
    """Parse extracted RTF text into reviewable staff rows; preserve source wording."""
    rows, warnings = [], []
    faculty_raw = "Подразделения вне факультетов"
    faculty_abbr = "ВФ"
    department = "Неуказанное подразделение"

    for line_number, raw_line in enumerate((text or "").splitlines(), start=1):
        line = " ".join(raw_line.split())
        if not line or PAGE_RE.fullmatch(line):
            continue
        if line.upper() in {"КАФЕДРЫ УНИВЕРСИТЕТА", "ФИЛИАЛЫ"}:
            if line.upper() == "ФИЛИАЛЫ":
                faculty_raw, faculty_abbr, department = (
                    "Подразделения вне факультетов", "ВФ", "Филиалы"
                )
            continue

        faculty_match = FACULTY_RE.match(line)
        if faculty_match:
            faculty_raw = line
            faculty_abbr = faculty_abbreviation(faculty_match.group(1))
            department = "Руководство факультета"
            continue

        department_match = DEPARTMENT_RE.match(line)
        if department_match:
            department = line
            continue

        match = STAFF_LINE_RE.match(line)
        if match:
            _, name, position = match.groups()
            name, position = name.strip(), position.strip()
            if not name or not position:
                warnings.append({"line": line_number, "text": raw_line.strip(), "reason": "Не удалось выделить ФИО или должность."})
                continue
            key_source = f"{source_list}|{line_number}|{name}|{faculty_raw}|{department}"
            source_row_key = hashlib.sha256(key_source.encode("utf-8")).hexdigest()[:32]
            if not re.search(r"[А-ЯЁа-яё]", name) or not re.search(r"\b[А-ЯЁA-Z]\.", name):
                warnings.append({"line": line_number, "text": raw_line.strip(), "reason": "Нестандартная запись ФИО; требуется ручная проверка."})
            rows.append({
                "source_row_key": source_row_key,
                "full_name_short": name,
                "faculty_raw": faculty_raw,
                "faculty_abbr": faculty_abbr,
                "department": department,
                "position_raw": position,
                "is_active": _active_on_reference_date(position),
                "source_line": line_number,
            })
            continue

        # Preserve top-level organizational headings for records outside faculties.
        if faculty_raw == "Подразделения вне факультетов" and len(line) <= 180:
            if re.search(r"[А-ЯЁа-яё]", line) and not re.match(r"^\d", line):
                department = line

    if not rows:
        warnings.append({"line": 0, "text": "", "reason": "Не найдено ни одной строки сотрудников. Проверьте формат RTF."})
    return rows, warnings


def staff_file_digest(file_storage):\n    file_storage.stream.seek(0)\n    digest = hashlib.sha256(file_storage.read()).hexdigest()\n    file_storage.stream.seek(0)\n    return digest\n\n\ndef read_staff_rtf(file_storage, source_list="01.10.2026"):
    filename = (file_storage.filename or "").lower()
    if not filename.endswith(".rtf"):
        raise ValueError("Для этого загрузчика нужен исходный файл RTF.")
    raw = file_storage.read()
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("Файл превышает ограничение 16 МБ.")
    try:
        rtf_source = raw.decode("cp1251")
    except UnicodeDecodeError:
        rtf_source = raw.decode("latin-1")
    extracted = rtf_to_text(rtf_source, encoding="cp1251")
    return parse_staff_text(extracted, source_list=source_list)


def author_name_candidates(staff_name):
    """Return exact normalized author-name matches; never choose among duplicates."""
    key = normalize_person_name(staff_name)
    if not key:
        return []
    matches = []
    for author in Author.query.all():
        values = [author.full_name]
        if author.name_variants:
            values.extend(author.name_variants.split(";"))
        if key in {normalize_person_name(value) for value in values if value}:
            matches.append(author)
    return matches


def suggest_author_match(staff):
    """Set matched/unmatched/ambiguous state, preserving manual decisions."""
    if staff.match_status == "manual":
        return staff
    candidates = author_name_candidates(staff.full_name_short)
    staff.match_candidates = [item.id for item in candidates]
    if len(candidates) == 1:
        staff.author_id = candidates[0].id
        staff.match_status = "matched"
        staff.matched_at = datetime.now(timezone.utc)
    elif len(candidates) > 1:
        staff.author_id = None
        staff.match_status = "ambiguous"
        staff.matched_at = None
    else:
        staff.author_id = None
        staff.match_status = "unmatched"
        staff.matched_at = None
    return staff


def upsert_staff_rows(rows, source_list, dry_run=False):
    """Idempotently stage staff rows. No deletes and no destructive author matching."""
    created = updated = skipped = 0
    errors = []
    seen_keys = set()

    for index, row in enumerate(rows, start=1):
        row_key = str(row.get("source_row_key") or "").strip()
        name = str(row.get("full_name_short") or "").strip()
        faculty_raw = str(row.get("faculty_raw") or "").strip()
        faculty_abbr = str(row.get("faculty_abbr") or "").strip()
        department = str(row.get("department") or "").strip()
        if not row_key or not name or not faculty_raw or not faculty_abbr or not department:
            errors.append({"row": index, "reason": "Не заполнен ключ строки, ФИО/инициалы, подразделение или кафедра."})
            skipped += 1
            continue
        if row_key in seen_keys:
            errors.append({"row": index, "reason": f"Повторяется ключ строки: {row_key}"})
            skipped += 1
            continue
        seen_keys.add(row_key)

        existing = FacultyStaff.query.filter_by(source_list=source_list, source_row_key=row_key).one_or_none()
        target = existing or FacultyStaff(source_list=source_list, source_row_key=row_key, match_status="unmatched")
        if existing:
            updated += 1
        else:
            created += 1

        target.full_name_short = name
        target.norm_key = normalize_person_name(name)
        target.faculty_raw = faculty_raw
        target.faculty_abbr = faculty_abbr
        target.department = department
        target.position_raw = str(row.get("position_raw") or "").strip() or None
        if existing and existing.match_status != "manual":
            suggest_author_match(target)
        elif not existing:
            suggest_author_match(target)
        if not dry_run:
            db.session.add(target)

    if dry_run:
        db.session.rollback()
    else:
        db.session.commit()
    return {"created": created, "updated": updated, "skipped": skipped, "errors": errors}
