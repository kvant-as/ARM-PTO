from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app import db, parse_form
from app.models import Department, Employee, Task, TaskType

main_bp = Blueprint("main", __name__)
CYRILLIC_UPPERCASE = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯІЎ"


def page(template, title, section="employees", status=200, **context):
    layout = "workspace.html" if request.headers.get("X-Requested-With") == "XMLHttpRequest" else "base.html"
    return render_template(layout, template=template, title=title, section=section, **context), status, {
        "Vary": "X-Requested-With",
        "Cache-Control": "no-store",
    }


def search_lower(column):
    if db.engine.dialect.name == "sqlite":
        return db.func.unicode_lower(column)
    # PostgreSQL may use a collation that only folds ASCII characters.
    return db.func.lower(db.func.translate(column, CYRILLIC_UPPERCASE, CYRILLIC_UPPERCASE.lower()))


@main_bp.route("/")
def index():
    search = request.args.get("q", "").strip()
    query = Employee.query.options(joinedload(Employee.department))
    if search:
        query = query.outerjoin(Employee.department)
        fields = tuple(search_lower(column) for column in (
            Employee.name, Employee.position, Employee.email, Department.name,
        ))
        for term in dict.fromkeys(search.lower().split()):
            query = query.filter(db.or_(*(field.contains(term, autoescape=True) for field in fields)))
    employees = query.order_by(Employee.name, Employee.id).all()
    return page("index.html", "Сотрудники", employees=employees, search=search)


@main_bp.route("/employee/<int:emp_id>")
def view_employee(emp_id):
    employee = db.get_or_404(Employee, emp_id)
    return page("view.html", employee.name, employee=employee)


@main_bp.route("/add", methods=["GET", "POST"])
def add_employee():
    return employee_form()


@main_bp.route("/edit/<int:emp_id>", methods=["GET", "POST"])
def edit_employee(emp_id):
    return employee_form(db.get_or_404(Employee, emp_id))


def employee_form(employee=None):
    form = {}
    errors = []
    if request.method == "POST":
        form = request.form
        data, errors = parse_form(form)
        matching_email = Employee.query.filter_by(email=data["email"])
        if employee is not None:
            matching_email = matching_email.filter(Employee.id != employee.id)
        if matching_email.first():
            errors.append("Сотрудник с таким e-mail уже существует.")

        current_department = str(employee.department_id) if employee and employee.department_id else ""
        selection = form.get("department_id", current_department)
        department = None
        new_name = ""
        if selection == "new":
            new_name = validate_department_name(form.get("new_department_name", ""), errors)
        elif selection:
            if selection.isascii() and selection.isdecimal() and len(selection) <= 10:
                department_id = int(selection)
                if department_id <= 2147483647:
                    department = db.session.get(Department, department_id)
            if department is None:
                errors.append("Выберите отдел из списка.")

        if not errors:
            record = employee if employee is not None else Employee()
            for field, value in data.items():
                setattr(record, field, value)
            record.hired_date = date.fromisoformat(data["hired_date"]) if data["hired_date"] else None
            record.department = Department(name=new_name) if new_name else department
            db.session.add(record)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                errors.append("Данные изменились во время сохранения. Проверьте e-mail и выбранный отдел.")
            else:
                flash("Изменения сохранены." if employee else "Сотрудник добавлен.", "success")
                return redirect(url_for("main.view_employee", emp_id=record.id), code=303)

    return page(
        "form.html", "Редактирование сотрудника" if employee else "Новый сотрудник",
        status=422 if errors else 200, employee=employee, form=form, errors=errors,
        departments=Department.query.order_by(Department.name).all(),
    )


@main_bp.post("/delete/<int:emp_id>")
def delete_employee(emp_id):
    employee = db.get_or_404(Employee, emp_id)
    db.session.delete(employee)
    db.session.commit()
    flash("Сотрудник удалён.", "success")
    return redirect(url_for("main.index"), code=303)


@main_bp.get("/departments")
def departments():
    rows = (
        db.session.query(Department, db.func.count(Employee.id))
        .outerjoin(Department.employees)
        .group_by(Department.id, Department.name)
        .order_by(Department.name)
        .all()
    )
    return page("departments.html", "Отделы", "departments", departments=rows)


@main_bp.get("/departments/<int:department_id>")
def view_department(department_id):
    department = db.get_or_404(Department, department_id)
    employees = Employee.query.filter_by(department_id=department_id).order_by(Employee.name).all()
    return page("department_view.html", department.name, "departments",
                department=department, employees=employees)


@main_bp.route("/departments/add", methods=["GET", "POST"])
def add_department():
    return department_form()


@main_bp.route("/departments/<int:department_id>/edit", methods=["GET", "POST"])
def edit_department(department_id):
    return department_form(db.get_or_404(Department, department_id))


def validate_department_name(value, errors, department_id=None):
    name = value.strip()
    if not name or len(name) > 120:
        errors.append("Укажите название отдела длиной от 1 до 120 символов.")
    else:
        matches = Department.query.filter_by(name=name)
        if department_id is not None:
            matches = matches.filter(Department.id != department_id)
        if matches.first():
            errors.append("Отдел с таким названием уже существует.")
    return name


def department_form(department=None):
    name = department.name if department else ""
    description = (department.description or "") if department else ""
    errors = []
    if request.method == "POST":
        name = validate_department_name(
            request.form.get("name", ""), errors, department.id if department else None
        )
        description = request.form.get("description", "").strip()
        if not errors:
            record = department if department else Department()
            record.name = name
            record.description = description
            db.session.add(record)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                errors.append("Отдел с таким названием уже существует.")
            else:
                flash("Изменения сохранены." if department else "Отдел добавлен.", "success")
                return redirect(url_for("main.departments"), code=303)

    return page(
        "department_form.html", "Редактирование отдела" if department else "Новый отдел",
        "departments", status=422 if errors else 200, errors=errors,
        name=name, description=description,
    )


@main_bp.post("/departments/<int:department_id>/delete")
def delete_department(department_id):
    department = db.get_or_404(Department, department_id)
    db.session.delete(department)
    db.session.commit()
    flash("Отдел удалён. Сотрудники отдела сохранены.", "success")
    return redirect(url_for("main.departments"), code=303)


@main_bp.get("/tasks")
def tasks():
    rows = Task.query.options(joinedload(Task.task_type)).order_by(Task.created_at.desc(), Task.id.desc()).all()
    return page("tasks.html", "Задачи", "tasks", tasks=rows)


@main_bp.get("/task-types")
def task_types():
    rows = (
        db.session.query(TaskType, db.func.count(Task.id))
        .outerjoin(Task, Task.type_id == TaskType.id)
        .group_by(TaskType.id, TaskType.name, TaskType.created_at)
        .order_by(TaskType.name)
        .all()
    )
    return page("task_types.html", "Типы задач", "task_types", task_types=rows)


@main_bp.app_errorhandler(404)
def not_found(_error):
    section = "departments" if request.path.startswith("/departments") else "employees"
    return page("not_found.html", "Страница не найдена", section, status=404)
