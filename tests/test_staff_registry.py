from app.models import FacultyStaff
from app.services.staff_registry import normalize_person_name


def test_normalize_person_name_handles_case_and_yo():
    assert normalize_person_name("ИВАНОВ Ё. И.") == "иванов е и"


def test_faculty_staff_is_independent_and_author_is_optional():
    assert FacultyStaff.author_id.property.columns[0].nullable is True
    assert FacultyStaff.__table__.c.is_active.default.arg is True
    assert FacultyStaff.__table__.c.match_status.default.arg == "unmatched"
