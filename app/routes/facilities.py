from collections import defaultdict

import sqlalchemy as sa
from flask import Blueprint, abort, render_template, request

from app.extensions import db
from app.models import Agency, BoilerHouse, Enterprise, Territory
from app.routes.admin import is_local_request, private_response, search_options


facilities_bp = Blueprint("facilities", __name__, url_prefix="/facilities")
facilities_bp.after_request(private_response)
PAGE_SIZE = 100


@facilities_bp.before_request
def protect_facilities():
    if not is_local_request():
        abort(403, "Технологические объекты доступны только на локальном компьютере.")


def tree_match(model, query):
    name = model.name
    if "№" in query:
        name = sa.func.replace(name, "№ ", "№")
        query = query.replace("№ ", "№")
    condition = search_options(sa.select(model.id, name), query).whereclause
    if condition is None:
        return sa.true()
    # A number can be a record code or part of a name such as "Котельная № 2".
    if query.startswith("№") and query[1:].isdigit():
        return sa.or_(condition, name.contains(query, autoescape=True))
    return condition


def enterprise_tree(show_all=False, query="", offset=0):
    stmt = sa.select(Enterprise.id, Enterprise.name)
    if not show_all:
        stmt = stmt.where(sa.exists().where(BoilerHouse.enterprise_id == Enterprise.id))
    enterprise_match = sa.true()
    house_match = sa.false()
    if query:
        # Find parents before pagination, even when several of their houses match.
        enterprise_match = tree_match(Enterprise, query)
        house_match = tree_match(BoilerHouse, query)
        parents = sa.select(BoilerHouse.enterprise_id).where(house_match)
        stmt = stmt.where(sa.or_(enterprise_match, Enterprise.id.in_(parents)))
    stmt = stmt.add_columns(
        enterprise_match.label("matched"),
        sa.func.count().over().label("total"),
        sa.func.count().over(partition_by=Enterprise.name).label("same_name"),
    )
    enterprises = db.session.execute(
        stmt.order_by(Enterprise.name, Enterprise.id).offset(offset).limit(PAGE_SIZE)
    ).all()

    houses = defaultdict(list)
    expanded = set()
    if enterprises:
        matched_parents = {row.id for row in enterprises if row.matched}
        stmt = (
            sa.select(
                BoilerHouse.enterprise_id, BoilerHouse.id, BoilerHouse.name,
                house_match.label("matched"),
                sa.func.count().over(partition_by=(BoilerHouse.enterprise_id, BoilerHouse.name)).label("same_name"),
            )
            .where(BoilerHouse.enterprise_id.in_([row.id for row in enterprises]))
            .order_by(BoilerHouse.name, BoilerHouse.id)
        )
        for house in db.session.execute(stmt):
            if house.matched:
                expanded.add(house.enterprise_id)
            if house.matched or house.enterprise_id in matched_parents:
                houses[house.enterprise_id].append(house)
    total = enterprises[0].total if enterprises else 0
    return dict(enterprises=enterprises, houses=houses, expanded=expanded, total=total)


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


def enterprise_info():
    return (
        sa.select(
            Enterprise.name.label("enterprise_name"),
            Enterprise.address.label("enterprise_address"),
            Territory.name.label("territory_name"), Enterprise.territory_id,
            Agency.name.label("agency_name"), Agency.short_name.label("agency_short_name"),
            Enterprise.agency_id,
        )
        .select_from(Enterprise)
        .outerjoin(Territory)
        .outerjoin(Agency)
    )


@facilities_bp.get("/enterprises/<int(signed=True):enterprise_id>/general")
def enterprise_general(enterprise_id):
    if not -(2**63) <= enterprise_id < 2**63:
        abort(404)
    info = db.session.execute(enterprise_info().where(Enterprise.id == enterprise_id)).one_or_none()
    if info is None:
        abort(404)
    return render_template("facilities/general.html", info=info, enterprise_only=True)


@facilities_bp.get("/boiler-houses/<int(signed=True):house_id>/general")
def general(house_id):
    if not -(2**31) <= house_id < 2**31:
        abort(404)
    stmt = (
        enterprise_info()
        .add_columns(
            BoilerHouse.name, BoilerHouse.address, BoilerHouse.registration_number,
            BoilerHouse.is_mini_chp, BoilerHouse.heat_output, BoilerHouse.electricity_output,
            BoilerHouse.connected_heat_load, BoilerHouse.notes,
        )
        .join(BoilerHouse)
        .where(BoilerHouse.id == house_id)
    )
    info = db.session.execute(stmt).one_or_none()
    if info is None:
        abort(404)
    return render_template("facilities/general.html", info=info)
