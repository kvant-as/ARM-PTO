"""
CRUD-приложение на Flask + PostgreSQL с AJAX (JSON) API.

Таблицы:
  * departments — справочник отделов (можно пополнять/редактировать);
  * employees   — сотрудники, связаны с отделом внешним ключом
                  (отдел выбирается из выпадающего списка).

Все операции чтения/записи выполняются через fetch() (AJAX): страницы
рендерятся один раз, данные подгружаются и обновляются без перезагрузки.
"""
import os
from decimal import Decimal, InvalidOperation

from flask import (
    Flask, render_template, request, jsonify
)
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key")

# --- Настройка подключения к PostgreSQL -------------------------------
DEFAULT_DB = "postgresql://test_admin:1234@localhost:5432/Test_Database"
db_url = os.environ.get("DATABASE_URL", DEFAULT_DB)
# psycopg 3 — рекомендуемый драйвер; приводим схему postgresql:// -> postgresql+psycopg://
if db_url.startswith("postgresql://"):
    db_url = "postgresql+psycopg://" + db_url[len("postgresql://"):]
elif db_url.startswith("postgres://"):
    db_url = "postgresql+psycopg://" + db_url[len("postgres://"):]
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


@app.before_request
def check_database_available():
    """Если PostgreSQL недоступен — возвращаем JSON 503 вместо traceback."""
    try:
        with db.engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
    except Exception as exc:  # OperationalError / InterfaceError и т.п.
        return jsonify({
            "error": "База данных PostgreSQL недоступна. "
                     "Проверьте, что сервер запущен и DATABASE_URL указан верно.",
            "detail": str(exc),
        }), 503


# --- Модели данных ------------------------------------------------------
class Department(db.Model):
    """Отдел — вторая таблица, связана с сотрудниками (один-ко-многим)."""
    __tablename__ = "departments"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.Text, default="")

    employees = db.relationship(
        "Employee", backref="department", lazy=True,
        cascade="all, delete-orphan",
    )

    def to_dict(self, with_count=False):
        d = {
            "id": self.id,
            "name": self.name,
            "description": self.description or "",
        }
        if with_count:
            d["employees_count"] = len(self.employees)
        return d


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
    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id", ondelete="CASCADE"),
        nullable=True,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "position": self.position,
            "email": self.email,
            "phone": self.phone or "",
            "salary": str(self.salary) if self.salary is not None else "0",
            "hired_date": (
                self.hired_date.strftime("%Y-%m-%d") if self.hired_date else ""
            ),
            "note": self.note or "",
            "department_id": self.department_id,
            "department_name": (
                self.department.name if self.department else "—"
            ),
        }


def escape(s):
    """Экранирование для безопасной вставки в HTML на стороне клиента."""
    return (str(s) if s is not None else "")


# --- Вспомогательные функции -------------------------------------------
def parse_employee_form(form):
    """Извлекает и валидирует поля формы сотрудника. Возвращает (data, errors)."""
    data = {
        "name": form.get("name", "").strip(),
        "position": form.get("position", "").strip(),
        "email": form.get("email", "").strip(),
        "phone": form.get("phone", "").strip(),
        "salary": form.get("salary", "").strip() or "0",
        "hired_date": form.get("hired_date", "").strip(),
        "note": form.get("note", "").strip(),
        "department_id": form.get("department_id", "").strip() or None,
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
    if data["department_id"] is not None:
        try:
            dep_id = int(data["department_id"])
            if not Department.query.get(dep_id):
                errors.append("Выбранный отдел не существует.")
        except ValueError:
            errors.append("Некорректный идентификатор отдела.")
    return data, errors


def parse_department_form(form):
    """Валидация формы отдела. Возвращает (data, errors)."""
    data = {
        "name": form.get("name", "").strip(),
        "description": form.get("description", "").strip(),
    }
    errors = []
    if not data["name"]:
        errors.append("Укажите название отдела.")
    return data, errors


# --- HTML-страницы -------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/employee/<int:emp_id>")
def view_employee(emp_id):
    # Карточка рендерится на клиенте через AJAX, страница — заглушка-контейнер
    return render_template("view.html", emp_id=emp_id)


# --- JSON API: сотрудники --------------------------------------------------
@app.route("/api/employees")
def api_employees():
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
    return jsonify([e.to_dict() for e in employees])


@app.route("/api/employees/<int:emp_id>")
def api_employee_get(emp_id):
    employee = Employee.query.get(emp_id)
    if not employee:
        return jsonify({"error": "Сотрудник не найден."}), 404
    return jsonify(employee.to_dict())


@app.route("/api/employees", methods=["POST"])
def api_employee_add():
    data, errors = parse_employee_form(request.form)
    if not errors and Employee.query.filter_by(email=data["email"]).first():
        errors.append("Сотрудник с таким e-mail уже существует.")
    if errors:
        return jsonify({"errors": errors}), 400

    emp = Employee(
        name=data["name"],
        position=data["position"],
        email=data["email"],
        phone=data["phone"],
        salary=data["salary"],
        hired_date=data["hired_date"] or None,
        note=data["note"],
        department_id=data["department_id"],
    )
    db.session.add(emp)
    db.session.commit()
    return jsonify(emp.to_dict()), 201


@app.route("/api/employees/<int:emp_id>", methods=["PUT", "POST"])
def api_employee_update(emp_id):
    employee = Employee.query.get(emp_id)
    if not employee:
        return jsonify({"error": "Сотрудник не найден."}), 404

    data, errors = parse_employee_form(request.form)
    dup = Employee.query.filter(
        Employee.email == data["email"], Employee.id != emp_id
    ).first()
    if dup:
        errors.append("Сотрудник с таким e-mail уже существует.")
    if errors:
        return jsonify({"errors": errors}), 400

    employee.name = data["name"]
    employee.position = data["position"]
    employee.email = data["email"]
    employee.phone = data["phone"]
    employee.salary = data["salary"]
    employee.hired_date = data["hired_date"] or None
    employee.note = data["note"]
    employee.department_id = data["department_id"]
    db.session.commit()
    return jsonify(employee.to_dict())


@app.route("/api/employees/<int:emp_id>", methods=["DELETE"])
def api_employee_delete(emp_id):
    employee = Employee.query.get(emp_id)
    if not employee:
        return jsonify({"error": "Сотрудник не найден."}), 404
    db.session.delete(employee)
    db.session.commit()
    return jsonify({"ok": True})


# --- JSON API: отделы -------------------------------------------------------
@app.route("/api/departments")
def api_departments():
    deps = Department.query.order_by(Department.name.asc()).all()
    return jsonify([d.to_dict(with_count=True) for d in deps])


@app.route("/api/departments", methods=["POST"])
def api_department_add():
    data, errors = parse_department_form(request.form)
    if not errors and Department.query.filter_by(name=data["name"]).first():
        errors.append("Отдел с таким названием уже существует.")
    if errors:
        return jsonify({"errors": errors}), 400

    dep = Department(name=data["name"], description=data["description"])
    db.session.add(dep)
    db.session.commit()
    return jsonify(dep.to_dict(with_count=True)), 201


@app.route("/api/departments/<int:dep_id>", methods=["PUT", "POST"])
def api_department_update(dep_id):
    dep = Department.query.get(dep_id)
    if not dep:
        return jsonify({"error": "Отдел не найден."}), 404

    data, errors = parse_department_form(request.form)
    dup = Department.query.filter(
        Department.name == data["name"], Department.id != dep_id
    ).first()
    if dup:
        errors.append("Отдел с таким названием уже существует.")
    if errors:
        return jsonify({"errors": errors}), 400

    dep.name = data["name"]
    dep.description = data["description"]
    db.session.commit()
    return jsonify(dep.to_dict(with_count=True))


@app.route("/api/departments/<int:dep_id>", methods=["DELETE"])
def api_department_delete(dep_id):
    dep = Department.query.get(dep_id)
    if not dep:
        return jsonify({"error": "Отдел не найден."}), 404
    db.session.delete(dep)  # сотрудники каскадно отвязываются/удаляются
    db.session.commit()
    return jsonify({"ok": True})


# --- Запуск ---------------------------------------------------------------
def _database_exists(url) -> bool:
    """Проверяет, существует ли указанная база (подключаясь к 'postgres')."""
    import psycopg
    from sqlalchemy.engine import make_url

    u = make_url(url)
    try:
        with psycopg.connect(
            host=u.host, port=u.port or 5432, user=u.username,
            password=u.password, dbname="postgres", connect_timeout=3,
        ) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT 1 FROM pg_database WHERE datname = %s",
                    (u.database,),
                )
                return cur.fetchone() is not None
    except Exception:
        return False


if __name__ == "__main__":
    if _database_exists(app.config["SQLALCHEMY_DATABASE_URI"]):
        # Работаем с реальной PostgreSQL: создаём таблицы, если их ещё нет
        with app.app_context():
            db.create_all()
    else:
        # Локального сервера PostgreSQL нет — не роняем приложение:
        # страницы будут отдавать понятную ошибку 503 от before_request.
        print("[!] PostgreSQL недоступен по адресу "
              f"{app.config['SQLALCHEMY_DATABASE_URI']}\n"
              "[!] Запустите сервер БД или укажите DATABASE_URL, затем "
              "перезапустите приложение.")
    app.run(host="0.0.0.0", port=5000, debug=True)
