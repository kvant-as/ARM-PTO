import os

from flask import (
    Flask, render_template, request, redirect, url_for, flash,blueprints
)
from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy()
def create_app():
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

    db.init_app(app)
    from app.routes import main_bp
    app.register_blueprint(main_bp)
    app.run(debug=True)
    return app
    
    
def parse_form(form):
    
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

