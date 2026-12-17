from collections import defaultdict
from hashlib import sha256

import sqlalchemy as sa
from flask import Blueprint, abort, render_template, request, url_for
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import aliased

from app.extensions import db
from app.models import (
    Agency, BoilerHouse, BoilerModel, BoilerType, BoilerUnit, BurnerModel,
    Enterprise, MeasurementUnit, Territory,
)
from app.routes.admin import (
    is_local_request, normalized_text, parse_value, private_response, search_options,
)


facilities_bp = Blueprint("facilities", __name__, url_prefix="/facilities")
facilities_bp.after_request(private_response)
PAGE_SIZE = 100
HOUSE_FIELDS = {
    "name": "Название",
    "address": "Адрес",
    "registration_number": "Регистрационный номер",
    "is_mini_chp": "Мини-ТЭЦ",
    "heat_output": "Производительность по ТЭ",
    "electricity_output": "Производительность по ЭЭ",
    "connected_heat_load": "Присоединённая тепловая нагрузка",
    "notes": "Примечания",
}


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


def enterprise_tree(show_all=False, query="", offset=0, limit=PAGE_SIZE, sort=""):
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
    if sort:
        name = sa.func.nullif(normalized_text(sa.func.trim(Enterprise.name)), "")
        stmt = stmt.order_by((name.asc() if sort == "asc" else name.desc()).nulls_last())
    # Keep page boundaries stable without a name sort and for duplicate names.
    enterprises = db.session.execute(stmt.order_by(Enterprise.id).offset(offset).limit(limit)).all()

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
    sort = request.args.get("sort", "")
    if not 0 <= offset < 2**31 or sort not in ("", "asc", "desc"):
        abort(400)
    # Refresh the part of the tree that has already been loaded.
    limit = min(10000, max(PAGE_SIZE, request.args.get("limit", PAGE_SIZE, type=int)))
    tree = enterprise_tree(request.args.get("all") == "1", request.args.get("q", "").strip(), offset, limit, sort)
    return {"html": render_template("facilities/tree.html", **tree), "total": tree["total"]}


def enterprise_info():
    return (
        sa.select(
            Enterprise.id.label("enterprise_id"), Enterprise.name.label("enterprise_name"),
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
    house = BoilerHouse(is_mini_chp=False) if request.args.get("new") == "1" else None
    return render_template("facilities/general.html", info=info, house=house)


def house_version(house):
    values = (house.id, house.enterprise_id, *(getattr(house, key) for key in HOUSE_FIELDS))
    return sha256(repr(values).encode()).hexdigest()


@facilities_bp.get("/boiler-houses/<int(signed=True):house_id>/general")
def general(house_id):
    if not -(2**31) <= house_id < 2**31:
        abort(404)
    stmt = (
        enterprise_info()
        .add_columns(BoilerHouse)
        .join(BoilerHouse)
        .where(BoilerHouse.id == house_id)
    )
    info = db.session.execute(stmt).one_or_none()
    if info is None:
        abort(404)
    house = info.BoilerHouse
    return render_template("facilities/general.html", info=info, house=house, version=house_version(house))


@facilities_bp.get("/boiler-houses/<int(signed=True):house_id>/units")
def units(house_id):
    if not -(2**31) <= house_id < 2**31:
        abort(404)
    thermal = aliased(MeasurementUnit)
    electrical = aliased(MeasurementUnit)
    stmt = (
        sa.select(
            BoilerModel.brand, BoilerType.name.label("type_name"),
            BoilerUnit.inventory_number, BoilerUnit.registration_number, BoilerUnit.commissioning_year,
            BurnerModel.brand.label("burner"),
            thermal.name.label("thermal_unit"), BoilerUnit.rated_thermal_power,
            BoilerUnit.primary_thermal_efficiency, BoilerUnit.backup_thermal_efficiency,
            electrical.name.label("electrical_unit"), BoilerUnit.rated_electrical_power,
            BoilerUnit.primary_electrical_efficiency, BoilerUnit.backup_electrical_efficiency,
        )
        .select_from(BoilerUnit)
        .outerjoin(BoilerModel)
        .outerjoin(BoilerType)
        .outerjoin(BurnerModel)
        .outerjoin(thermal, thermal.id == BoilerUnit.thermal_power_unit_id)
        .outerjoin(electrical, electrical.id == BoilerUnit.electrical_power_unit_id)
        .where(BoilerUnit.boiler_house_id == house_id)
        .order_by(BoilerUnit.id)
    )
    rows = db.session.execute(stmt).all()
    if not rows and db.session.get(BoilerHouse, house_id) is None:
        abort(404)
    return render_template("facilities/units.html", units=rows)


def current_house(house_id):
    if not -(2**31) <= house_id < 2**31:
        abort(404)
    house = db.session.get(BoilerHouse, house_id, with_for_update=True)
    if house is None:
        abort(404)
    if request.form.get("version") != house_version(house):
        abort(409, "Данные котельной изменились. Обновите карточку.")
    return house


@facilities_bp.errorhandler(409)
def stale_data(error):
    return {"message": error.description}, 409


@facilities_bp.post("/enterprises/<int(signed=True):enterprise_id>/boiler-houses")
@facilities_bp.post("/boiler-houses/<int(signed=True):house_id>/save")
def save_house(enterprise_id=None, house_id=None):
    if house_id is None:
        if not -(2**63) <= enterprise_id < 2**63 or db.session.get(Enterprise, enterprise_id) is None:
            abort(404)
        house = BoilerHouse(enterprise_id=enterprise_id)
    else:
        house = current_house(house_id)

    mini_chp = request.form.get("is_mini_chp", "1" if house.is_mini_chp else "0")
    values = {}
    for key, label in HOUSE_FIELDS.items():
        if key == "electricity_output" and mini_chp != "1":
            continue
        if house_id is not None and key not in request.form:
            continue
        try:
            values[key] = parse_value(BoilerHouse.__table__.c[key])
        except ValueError as exc:
            return {"field": key, "message": f"{label} — {exc}."}, 422
    for key, value in values.items():
        setattr(house, key, value)
    db.session.add(house)
    try:
        db.session.flush()
        result = {
            "url": url_for("facilities.general", house_id=house.id),
            "units_url": url_for("facilities.units", house_id=house.id),
            "name": house.name,
            "message": "Котельная добавлена." if house_id is None else "Изменения сохранены.",
        }
        db.session.commit()
    except (IntegrityError, DataError):
        db.session.rollback()
        return {"message": "Не удалось сохранить котельную. Проверьте данные и выбранное предприятие."}, 422
    return result, 201 if house_id is None else 200


@facilities_bp.post("/boiler-houses/<int(signed=True):house_id>/delete")
def delete_house(house_id):
    house = current_house(house_id)
    enterprise_id = house.enterprise_id
    try:
        db.session.delete(house)
        db.session.flush()
        has_houses = db.session.scalar(sa.select(sa.exists().where(BoilerHouse.enterprise_id == enterprise_id)))
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return {"message": "Удаление невозможно. У котельной есть связанные записи."}, 409
    return {
        "message": "Котельная удалена.",
        "url": url_for("facilities.enterprise_general", enterprise_id=enterprise_id),
        "has_houses": has_houses,
    }
