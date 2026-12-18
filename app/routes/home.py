from flask import Blueprint, render_template

from app.extensions import db
from app.routes.admin import is_local_request
from app.routes.admin_labels import TABLES, TITLES


home_bp = Blueprint("home", __name__)


@home_bp.route("/")
def index():
    if not is_local_request():
        return render_template("home/index.html", groups={})
    field_counts = {name: len(db.metadata.tables[name].c) for name in TITLES}
    return render_template("home/index.html", groups=TABLES, field_counts=field_counts)


@home_bp.route("/about")
def about():
    return render_template(
        "home/about.html",
        app_name="АРМ ПТО",
        version="1.0.0",
        technologies=[
            "Python",
            "Flask",
            "SQLAlchemy",
            "PostgreSQL"
        ]
    )
