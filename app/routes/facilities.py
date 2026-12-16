from collections import defaultdict

import sqlalchemy as sa
from flask import Blueprint, abort, render_template, request

from app.extensions import db
from app.models import BoilerHouse, Enterprise
from app.routes.admin import is_local_request, private_response, search_options


facilities_bp = Blueprint("facilities", __name__, url_prefix="/facilities")
facilities_bp.after_request(private_response)
PAGE_SIZE = 100


@facilities_bp.before_request
def protect_facilities():
    if not is_local_request():
        abort(403, "Технологические объекты доступны только на локальном компьютере.")


def enterprise_tree(show_all=False, query="", offset=0):
    stmt = sa.select(Enterprise.id, Enterprise.name)
    if not show_all:
        stmt = stmt.where(sa.exists().where(BoilerHouse.enterprise_id == Enterprise.id))
    if query:
        stmt = search_options(stmt, query)
    stmt = stmt.add_columns(
        sa.func.count().over().label("total"),
        sa.func.count().over(partition_by=Enterprise.name).label("same_name"),
    )
    enterprises = db.session.execute(
        stmt.order_by(Enterprise.name, Enterprise.id).offset(offset).limit(PAGE_SIZE)
    ).all()

    houses = defaultdict(list)
    if enterprises:
        stmt = (
            sa.select(
                BoilerHouse.enterprise_id, BoilerHouse.id, BoilerHouse.name,
                sa.func.count().over(partition_by=(BoilerHouse.enterprise_id, BoilerHouse.name)).label("same_name"),
            )
            .where(BoilerHouse.enterprise_id.in_([row.id for row in enterprises]))
            .order_by(BoilerHouse.name, BoilerHouse.id)
        )
        for house in db.session.execute(stmt):
            houses[house.enterprise_id].append(house)
    total = enterprises[0].total if enterprises else 0
    return dict(enterprises=enterprises, houses=houses, total=total)


@facilities_bp.get("/")
def index():
    return render_template("facilities/index.html", **enterprise_tree())


@facilities_bp.get("/enterprises")
def enterprises():
    offset = request.args.get("offset", 0, type=int)
    if not 0 <= offset < 2**31:
        abort(400)
    tree = enterprise_tree(request.args.get("all") == "1", request.args.get("q", "").strip(), offset)
    return {"html": render_template("facilities/tree.html", **tree), "total": tree["total"]}
