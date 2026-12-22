from app.models import FacultyStaff
from app.services.staff_registry import (
    _active_on_reference_date,
    faculty_abbreviation,
    normalize_person_name,
    parse_staff_text,
)


def test_normalize_person_name_handles_case_and_yo():
    assert normalize_person_name("ИВАНОВ Ё. И.") == "иванов е и"


def test_faculty_abbreviation_is_provisional_acronym():
    assert faculty_abbreviation("Факультет информационных технологий и робототехники") == "ИТИР"


def test_parse_staff_text_keeps_faculty_department_and_position():
    source = """
    Факультет информационных технологий и робототехники
    1.Иванов И.А.              доцент 0.5ст. по 30.06.2027
    Кафедра "Робототехнические системы"
    1.Петров П.П.              ст.препод.
    """
    rows, warnings = parse_staff_text(source)
    assert len(rows) == 2
    assert rows[0]["full_name_short"] == "Иванов И.А."
    assert rows[0]["department"] == "Руководство факультета"
    assert rows[0]["position_raw"] == "доцент 0.5ст. по 30.06.2027"
    assert rows[1]["department"] == 'Кафедра "Робототехнические системы"'
    assert not warnings


def test_parse_staff_text_preserves_non_faculty_units():
    source = """
    Ректорат
    1.Гусев О.К.               ректор
    ФИЛИАЛЫ
    Филиал БНТУ г. Солигорск
    1.Речиц С.Н.               директор
    """
    rows, _ = parse_staff_text(source)
    assert rows[0]["faculty_abbr"] == "ВФ"
    assert rows[0]["department"] == "Ректорат"
    assert rows[1]["department"] == "Филиал БНТУ г. Солигорск"


def test_employment_status_is_interpreted_at_2026_10_01():
    assert _active_on_reference_date("ассистент уволен 06.10.2026") is True
    assert _active_on_reference_date("ассистент уволен 15.09.2026") is False
    assert _active_on_reference_date("ст.препод. с 05.10.2026") is False
    assert _active_on_reference_date("доцент по 30.09.2026") is False


def test_faculty_staff_is_independent_and_author_is_optional():
    assert FacultyStaff.author_id.property.columns[0].nullable is True
    assert FacultyStaff.__table__.c.is_active.default.arg is True
    assert FacultyStaff.__table__.c.match_status.default.arg == "unmatched"

def test_parse_staff_text_supports_tab_separated_columns():
    rows, warnings = parse_staff_text("Ректорат\n1.Гусев О.К.\tректор")
    assert len(rows) == 1
    assert rows[0]["full_name_short"] == "Гусев О.К."
    assert rows[0]["position_raw"] == "ректор"
    assert not warnings
