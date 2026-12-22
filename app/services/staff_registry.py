from datetime import datetime, timezone
import re
import unicodedata

from sqlalchemy import UniqueConstraint

from .models import Author, FacultyStaff, db


def normalize_person_name(value):
    """Normalize a name for conservative exact matching, without guessing initials."""
    value = unicodedata.normalize("NFKC", value or "").casefold().replace("ё", "е")
    value = re.sub(r"[^0-9a-zа-я]+", " ", value, flags=re.IGNORECASE)
    return " ".join(value.split())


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
    """Idempotently stage staff rows. No deletes and no destructive author matching.

    Each row must include a stable source_row_key from the source document (preferably
    its sheet/row number), full_name_short, faculty_raw, faculty_abbr and department.
    """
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
            errors.append({"row": index, "reason": "Не заполнен ключ строки, ФИО/инициалы, факультет или кафедра."})
            skipped += 1
            continue
        if row_key in seen_keys:
            errors.append({"row": index, "reason": f"Повторяется ключ строки: {row_key}"})
            skipped += 1
            continue
        seen_keys.add(row_key)

        existing = FacultyStaff.query.filter_by(
            source_list=source_list, source_row_key=row_key
        ).one_or_none()
        if existing:
            target = existing
            updated += 1
        else:
            target = FacultyStaff(
                source_list=source_list,
                source_row_key=row_key,
                match_status="unmatched",
            )
            created += 1

        target.full_name_short = name
        target.norm_key = normalize_person_name(name)
        target.faculty_raw = faculty_raw
        target.faculty_abbr = faculty_abbr
        target.department = department
        target.position_raw = (str(row.get("position_raw") or "").strip() or None)
        if "is_active" in row:
            target.is_active = bool(row["is_active"])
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
