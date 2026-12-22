from flask import Blueprint, render_template, request

from ..models import FacultyStaff

staff_bp = Blueprint("staff", __name__, url_prefix="/staff")


@staff_bp.get("/")
def index():
    search = request.args.get("q", "").strip()
    faculty = request.args.get("faculty", "").strip()
    department = request.args.get("department", "").strip()
    status = request.args.get("status", "active")

    query = FacultyStaff.query
    if search:
        query = query.filter(FacultyStaff.full_name_short.ilike(f"%{search}%"))
    if faculty:
        query = query.filter(FacultyStaff.faculty_abbr == faculty)
    if department:
        query = query.filter(FacultyStaff.department == department)
    if status == "active":
        query = query.filter(FacultyStaff.is_active.is_(True))
    elif status == "inactive":
        query = query.filter(FacultyStaff.is_active.is_(False))

    faculty_options = [
        row[0] for row in FacultyStaff.query.with_entities(FacultyStaff.faculty_abbr)
        .distinct().order_by(FacultyStaff.faculty_abbr).all()
    ]
    department_query = FacultyStaff.query
    if faculty:
        department_query = department_query.filter(FacultyStaff.faculty_abbr == faculty)
    department_options = [
        row[0] for row in department_query.with_entities(FacultyStaff.department)
        .distinct().order_by(FacultyStaff.department).all()
    ]
    staff = query.order_by(FacultyStaff.faculty_abbr, FacultyStaff.department, FacultyStaff.full_name_short).all()
    return render_template(
        "staff.html",
        staff=staff,
        search=search,
        faculty=faculty,
        department=department,
        status=status,
        faculty_options=faculty_options,
        department_options=department_options,
    )
