import os
from datetime import date
from decimal import Decimal, InvalidOperation

import click
from flask import Flask
from flask.cli import with_appcontext
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event, inspect

db = SQLAlchemy()


def create_app():
    app = Flask(__name__)
    app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
        "DATABASE_URL", "postgresql://test_admin:1234@localhost:5432/Test_Database"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)
    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            event.listen(db.engine, "connect", configure_sqlite)
    from app.routes import main_bp

    app.register_blueprint(main_bp)
    app.cli.add_command(init_db)
    return app


def configure_sqlite(connection, _record):
    connection.execute("PRAGMA foreign_keys=ON")
    connection.create_function(
        "unicode_lower", 1, lambda value: value.lower() if value is not None else None,
        deterministic=True,
    )


@click.command("init-db")
@with_appcontext
def init_db():
    """Create the tables and upgrade an existing employees table."""
    from app.models import Employee

    with db.engine.begin() as connection:
        db.metadata.create_all(connection)
        schema = inspect(connection)
        columns = schema.get_columns("employees")
        if not any(column["name"] == "department_id" for column in columns):
            connection.exec_driver_sql(
                "ALTER TABLE employees ADD COLUMN department_id INTEGER "
                "REFERENCES departments (id) ON DELETE SET NULL"
            )
        for index in Employee.__table__.indexes:
            index.create(connection, checkfirst=True)
        if not any(column["name"] == "description" for column in schema.get_columns("departments")):
            connection.exec_driver_sql("ALTER TABLE departments ADD COLUMN description TEXT")
    click.echo("Схема базы данных готова.")


def parse_form(form):
    data = {
        field: form.get(field, "").strip()
        for field in ("name", "position", "email", "phone", "salary", "hired_date", "note")
    }
    errors = []
    for field, label in (
        ("name", "Имя"), ("position", "Должность"), ("email", "E-mail"), ("phone", "Телефон")
    ):
        limit = 50 if field == "phone" else 120
        if len(data[field]) > limit:
            errors.append(f"Поле «{label}» должно содержать до {limit} символов.")
    if not data["name"]:
        errors.append("Укажите имя сотрудника.")
    if not data["position"]:
        errors.append("Укажите должность.")
    if "@" not in data["email"]:
        errors.append("Укажите корректный e-mail.")
    try:
        salary = Decimal(data["salary"] or "0")
        if not salary.is_finite() or not 0 <= salary <= Decimal("9999999999.99"):
            raise InvalidOperation
        if salary != salary.quantize(Decimal("0.01")):
            raise InvalidOperation
        data["salary"] = salary
    except InvalidOperation:
        errors.append("Укажите зарплату от 0 до 9 999 999 999,99 с точностью до двух знаков.")
    if data["hired_date"]:
        try:
            date.fromisoformat(data["hired_date"])
        except ValueError:
            errors.append("Укажите корректную дату приёма на работу.")
    return data, errors
