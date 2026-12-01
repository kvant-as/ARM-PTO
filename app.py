"""
CRUD-приложение на Flask + PostgreSQL.

Возможности: просмотр списка записей, детальная карточка,
добавление, редактирование и удаление записей.
"""
import os

from flask import (
    Flask, render_template, request, redirect, url_for, flash
)
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key")

# --- Настройка подключения к PostgreSQL -------------------------------
# Можно переопределить через переменную окружения DATABASE_URL, например:
# export DATABASE_URL="postgresql://user:pass@host:5432/dbname"
DEFAULT_DB = "postgresql://test_admin:1234@localhost:5432/Test_Database"
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", DEFAULT_DB
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


# --- Модель данных -----------------------------------------------------
class Employee(db.Model):
    __tablename__ = "employees"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    position = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(50), default="")
    salary = db.Column(db.Numeric(12, 2), default=0)
    hired_date = db.Column(db.Date, nullable=True)
    note = db.Column(db.Text, default="")

    def __repr__(self):
        return f"<Employee {self.id} {self.name}>"


# --- Вспомогательные функции -------------------------------------------
def parse_form(form):
    """Извлекает и валидирует поля из формы. Возвращает (data, errors)."""
    data = {
        "name": form.get("name", "").strip(),
        "position": form.get("position", "").strip(),
        "email": form.get("email", "").strip(),
        "phone": form.get("phone", "").strip(),
        "salary": form.get("salary", "").strip() or "0",
        "hired_date": form.get("hired_date", "").strip(),
        "note": form.get("note", "").strip(),
    }
    errors = []
    if not data["name"]:
        errors.append("Укажите имя сотрудника.")
    if not data["position"]:
        errors.append("Укажите должность.")
    if not data["email"] or "@" not in data["email"]:
        errors.append("Укажите корректный e-mail.")
    try:
        float(data["salary"])
    except ValueError:
        errors.append("Зарплата должна быть числом.")
    return data, errors


# --- Маршруты ------------------------------------------------------------
@app.route("/")
def index():
    search = request.args.get("q", "").strip()
    query = Employee.query
    if search:
        like = f"%{search}%"
        query = query.filter(
            db.or_(
                Employee.name.ilike(like),
                Employee.position.ilike(like),
                Employee.email.ilike(like),
            )
        )
    employees = query.order_by(Employee.name.asc()).all()
    return render_template("index.html", employees=employees, search=search)


@app.route("/employee/<int:emp_id>")
def view_employee(emp_id):
    employee = Employee.query.get_or_404(emp_id)
    return render_template("view.html", employee=employee)


@app.route("/add", methods=["GET", "POST"])
def add_employee():
    if request.method == "POST":
        data, errors = parse_form(request.form)
        if not errors and Employee.query.filter_by(email=data["email"]).first():
            errors.append("Сотрудник с таким e-mail уже существует.")
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("form.html", employee=None, form=data)

        emp = Employee(
            name=data["name"],
            position=data["position"],
            email=data["email"],
            phone=data["phone"],
            salary=data["salary"],
            hired_date=data["hired_date"] or None,
            note=data["note"],
        )
        db.session.add(emp)
        db.session.commit()
        flash(f"Сотрудник «{emp.name}» добавлен.", "success")
        return redirect(url_for("view_employee", emp_id=emp.id))
    return render_template("form.html", employee=None, form=None)


@app.route("/edit/<int:emp_id>", methods=["GET", "POST"])
def edit_employee(emp_id):
    employee = Employee.query.get_or_404(emp_id)
    if request.method == "POST":
        data, errors = parse_form(request.form)
        dup = Employee.query.filter(
            Employee.email == data["email"], Employee.id != emp_id
        ).first()
        if dup:
            errors.append("Сотрудник с таким e-mail уже существует.")
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("form.html", employee=employee, form=data)

        employee.name = data["name"]
        employee.position = data["position"]
        employee.email = data["email"]
        employee.phone = data["phone"]
        employee.salary = data["salary"]
        employee.hired_date = data["hired_date"] or None
        employee.note = data["note"]
        db.session.commit()
        flash("Изменения сохранены.", "success")
        return redirect(url_for("view_employee", emp_id=employee.id))
    return render_template("form.html", employee=employee, form=None)


@app.route("/delete/<int:emp_id>", methods=["POST"])
def delete_employee(emp_id):
    employee = Employee.query.get_or_404(emp_id)
    name = employee.name
    db.session.delete(employee)
    db.session.commit()
    flash(f"Запись «{name}» удалена.", "warning")
    return redirect(url_for("index"))


# --- Запуск ---------------------------------------------------------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(host="0.0.0.0", port=5000, debug=True)
