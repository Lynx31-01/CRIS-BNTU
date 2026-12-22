from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..models import FacultyStaff, db
from ..services.staff_registry import read_staff_rtf, staff_file_digest, upsert_staff_rows

staff_bp = Blueprint("staff", __name__, url_prefix="/staff")
SOURCE_LIST = "01.10.2026"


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
    staff = query.order_by(
        FacultyStaff.faculty_abbr, FacultyStaff.department, FacultyStaff.full_name_short
    ).all()
    return render_template(
        "staff.html", staff=staff, search=search, faculty=faculty,
        department=department, status=status, faculty_options=faculty_options,
        department_options=department_options,
    )


@staff_bp.route("/import", methods=["GET", "POST"])
def import_preview():
    if request.method == "GET":
        return render_template("staff_import.html")
    file = request.files.get("file")
    if not file or not file.filename:
        flash("Выберите исходный RTF-файл.", "error")
        return redirect(url_for("staff.import_preview"))
    try:
        digest = staff_file_digest(file)
        rows, warnings = read_staff_rtf(file, SOURCE_LIST)
    except Exception as exc:
        flash(f"Не удалось прочитать список: {exc}", "error")
        return redirect(url_for("staff.import_preview"))
    return render_template(
        "staff_import_preview.html", rows=rows, warnings=warnings,
        source_list=SOURCE_LIST, filename=file.filename, expected_digest=digest,
    )


@staff_bp.post("/import/confirm")
def import_confirm():
    file = request.files.get("file")
    if not file or not file.filename:
        flash("Для подтверждения выберите тот же RTF-файл повторно.", "error")
        return redirect(url_for("staff.import_preview"))
    try:
        if staff_file_digest(file) != request.form.get("expected_digest"):
            raise ValueError("Файл отличается от того, который был показан в предварительном просмотре.")
        rows, warnings = read_staff_rtf(file, SOURCE_LIST)
        result = upsert_staff_rows(rows, SOURCE_LIST, dry_run=False)
        flash(
            f"Импорт списка {SOURCE_LIST}: добавлено {result['created']}, "
            f"обновлено {result['updated']}, пропущено {result['skipped']}. "
            f"Строк с предупреждениями: {len(warnings)}.",
            "success",
        )
    except Exception as exc:
        db.session.rollback()
        flash(f"Импорт не выполнен: {exc}", "error")
    return redirect(url_for("staff.index"))
