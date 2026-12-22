from app.models import FacultyStaff
from app.services.staff_registry import normalize_person_name


def test_normalize_person_name_handles_case_and_yo():
    assert normalize_person_name("ИВАНОВ Ё. И.") == "иванов е и"


def test_faculty_staff_is_independent_and_author_is_optional():
    assert FacultyStaff.author_id.property.columns[0].nullable is True
    assert FacultyStaff.__table__.c.is_active.default.arg is True
    assert FacultyStaff.__table__.c.match_status.default.arg == "unmatched"

def test_employment_status_is_interpreted_at_2026_10_01():
    assert _active_on_reference_date("ассистент уволен 06.10.2026") is True
    assert _active_on_reference_date("ассистент уволен 15.09.2026") is False
    assert _active_on_reference_date("ст.препод. с 05.10.2026") is False
    assert _active_on_reference_date("доцент по 30.09.2026") is False
