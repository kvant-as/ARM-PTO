import json
from collections import defaultdict
from hashlib import sha256

import sqlalchemy as sa
from flask import Blueprint, abort, render_template, request, url_for
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import aliased

from app.extensions import db
from app.models import (
    Agency, BoilerFlush, BoilerFuel, BoilerHouse, BoilerModel, BoilerPerformanceTest,
    BoilerType, BoilerUnit, BurnerModel, Enterprise, MeasurementUnit, Territory,
)
from app.routes.admin import (
    display, field_type, is_local_request, normalized_text, parse_value, private_response, search_options,
)
from app.routes.admin_labels import LABELS, TITLES
from app.routes.duplicates import confirmation_required, object_matches
from app.routes.references import deletion_references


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
UNIT_COLUMNS = [BoilerUnit.__table__.c[key] for key in (
    "boiler_model_id", "boiler_type_id", "inventory_number", "registration_number",
    "commissioning_year", "burner_id", "thermal_power_unit_id", "rated_thermal_power",
    "primary_thermal_efficiency", "backup_thermal_efficiency",
    "electrical_power_unit_id", "rated_electrical_power",
    "primary_electrical_efficiency", "backup_electrical_efficiency",
)]
UNIT_LABELS = {
    **LABELS, "boiler_model_id": "Марка", "boiler_type_id": "Тип", "burner_id": "Горелка",
    "thermal_power_unit_id": "Единица тепловой мощности",
    "electrical_power_unit_id": "Единица электрической мощности",
}
DETAIL_TABLES = {
    "fuels": BoilerFuel.__table__,
    "tests": BoilerPerformanceTest.__table__,
    "flushes": BoilerFlush.__table__,
}
DETAIL_COLUMNS = {
    key: [c for c in table.c if c.name not in ("id", "boiler_unit_id")]
    for key, table in DETAIL_TABLES.items()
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
    return render_template(
        "facilities/index.html", house_fields=HOUSE_FIELDS, detail_columns=DETAIL_COLUMNS,
        labels=LABELS, titles=TITLES, field_type=field_type, **enterprise_tree(),
    )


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


def detail_query(key):
    table = DETAIL_TABLES[key]
    stmt = sa.select(table)
    for column in DETAIL_COLUMNS[key]:
        if column.foreign_keys:
            target = next(iter(column.foreign_keys)).column.table
            if "name" in target.c:
                stmt = stmt.outerjoin(target, column == target.c.id).add_columns(
                    target.c.name.label(column.name + "_label"))
        if isinstance(column.type, sa.DateTime):
            stmt = stmt.order_by(column.desc())
    return stmt.order_by(table.c.id)


def unit_details(unit_ids):
    # Fetch each section once for the house. Never load document contents here.
    result = {}
    for key, table in DETAIL_TABLES.items():
        groups = result[key] = defaultdict(list)
        if not unit_ids:
            continue
        stmt = detail_query(key).where(table.c.boiler_unit_id.in_(unit_ids))
        for row in db.session.execute(stmt).mappings():
            groups[row.boiler_unit_id].append(row)
    return result


@facilities_bp.get("/boiler-houses/<int(signed=True):house_id>/units")
def units(house_id):
    if not -(2**31) <= house_id < 2**31:
        abort(404)
    thermal = aliased(MeasurementUnit)
    electrical = aliased(MeasurementUnit)
    stmt = (
        sa.select(
            *BoilerUnit.__table__.c,
            BoilerModel.brand.label("boiler_model_id_label"), BoilerType.name.label("boiler_type_id_label"),
            BurnerModel.brand.label("burner_id_label"), thermal.name.label("thermal_power_unit_id_label"),
            electrical.name.label("electrical_power_unit_id_label"),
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
    rows = db.session.execute(stmt).mappings().all()
    if not rows and db.session.get(BoilerHouse, house_id) is None:
        abort(404)
    return render_template(
        "facilities/units.html", units=rows, house_id=house_id, columns=UNIT_COLUMNS,
        details=unit_details([row.id for row in rows]), detail_columns=DETAIL_COLUMNS, detail_tables=DETAIL_TABLES,
        labels=UNIT_LABELS, titles=TITLES, field_type=field_type, unit_version=unit_version,
    )


def unit_version(row, table=BoilerUnit.__table__):
    values = tuple(row[c.name] for c in table.columns)
    return sha256(repr(values).encode()).hexdigest()


def current_unit(house_id, unit_id, version=None):
    if not -(2**31) <= house_id < 2**31 or not -(2**31) <= unit_id < 2**31:
        abort(404)
    stmt = sa.select(BoilerUnit).where(BoilerUnit.id == unit_id, BoilerUnit.boiler_house_id == house_id)
    if request.method == "POST":
        stmt = stmt.with_for_update()
    unit = db.session.scalar(stmt)
    if unit is None:
        abort(404)
    if request.method == "POST" and version != unit_version(vars(unit)):
        abort(409, f"Котлоагрегат № {unit_id} изменился. Обновите данные.")
    return unit


def unit_value(column, data):
    value = parse_value(column, data)
    if column.foreign_keys and value is not None:
        target = next(iter(column.foreign_keys)).column
        if db.session.scalar(sa.select(target).where(target == value)) is None:
            raise ValueError("запись не найдена, выберите другую")
    return value


def current_detail(unit_id, key, detail_id, version):
    if key not in DETAIL_TABLES or not -(2**31) <= detail_id < 2**31:
        abort(404)
    table = DETAIL_TABLES[key]
    stmt = sa.select(table).with_for_update() if request.method == "POST" else detail_query(key)
    row = db.session.execute(stmt.where(
        table.c.boiler_unit_id == unit_id, table.c.id == detail_id,
    )).mappings().one_or_none()
    if row is None:
        abort(404)
    if request.method == "POST" and version != unit_version(row, table):
        abort(409, f"{TITLES[table.name]} — запись № {detail_id} изменилась. Обновите данные.")
    return row


def prepare_details(unit, records):
    if not isinstance(records, list):
        abort(400)
    pending = defaultdict(list)
    seen = set()
    fuels = {}
    for index, record in enumerate(records):
        if not isinstance(record, dict) or not all(isinstance(v, str) for v in record.values()):
            abort(400)
        key = record.get("kind")
        if key not in DETAIL_TABLES:
            abort(400)
        values = {"boiler_unit_id": unit.id}
        if record.get("id"):
            try:
                detail_id = int(record["id"])
            except ValueError:
                abort(400)
            if unit.id is None or (key, detail_id) in seen:
                abort(400)
            seen.add((key, detail_id))
            values.update(current_detail(unit.id, key, detail_id, record.get("version")))
        try:
            for column in DETAIL_COLUMNS[key]:
                name = column.name
                if name in values and name not in record:
                    continue
                value = unit_value(column, record)
                if isinstance(column.type, sa.DateTime) and name in values and len(record[name]) == 10:
                    # The editor changes the date only. Keep the recorded time.
                    value = values[name].replace(year=value.year, month=value.month, day=value.day)
                values[name] = value
        except ValueError as exc:
            return None, {"detail_index": index, "field": column.name, "message": f"{LABELS[column.name]} — {exc}."}
        if key == "fuels":
            identity = (values["fuel_type_id"], values["is_primary"])
            if identity in fuels:
                return None, {"detail_index": index, "field": "fuel_type_id",
                              "message": "Такой вид топлива с тем же признаком уже добавлен."}
            fuels[identity] = index
        pending[key].append(values)
    if fuels and unit.id is not None:
        stmt = sa.select(BoilerFuel).where(BoilerFuel.boiler_unit_id == unit.id)
        for fuel in db.session.scalars(stmt):
            identity = (fuel.fuel_type_id, fuel.is_primary)
            if ("fuels", fuel.id) not in seen and identity in fuels:
                return None, {"detail_index": fuels[identity], "field": "fuel_type_id",
                              "message": f"Такое топливо с тем же признаком уже есть в записи № {fuel.id}."}
    return pending, None


def prepare_units(house_id, changes):
    # Validate the whole batch before changing any objects in the session.
    pending = []
    seen = set()
    for index, raw in enumerate(changes):
        try:
            data = json.loads(raw)
        except ValueError:
            abort(400)
        if not isinstance(data, dict):
            abort(400)
        records = data.pop("details", [])
        if not all(isinstance(v, str) for v in data.values()):
            abort(400)
        key = data.get("id")
        if key:
            try:
                unit_id = int(key)
            except ValueError:
                abort(400)
            if unit_id in seen:
                abort(400)
            seen.add(unit_id)
            unit = current_unit(house_id, unit_id, data.get("version"))
        else:
            unit = BoilerUnit(boiler_house_id=house_id)
        values = {}
        for column in UNIT_COLUMNS:
            name = column.name
            if key and (name not in data or data[name] == display(getattr(unit, name))):
                continue
            try:
                values[name] = unit_value(column, data)
            except ValueError as exc:
                return [], {"unit_index": index, "field": name, "message": f"{UNIT_LABELS[name]} — {exc}."}
        details, error = prepare_details(unit, records)
        if error:
            return [], {"unit_index": index, **error}
        pending.append((unit, values, details))
    return pending, None


@facilities_bp.route("/boiler-houses/<int(signed=True):house_id>/units/<int(signed=True):unit_id>/"
                     "<key>/<int(signed=True):detail_id>/delete", methods=["GET", "POST"])
def delete_detail(house_id, unit_id, key, detail_id):
    unit = current_unit(house_id, unit_id, request.form.get("unit_version"))
    record = current_detail(unit_id, key, detail_id, request.form.get("version"))
    table = DETAIL_TABLES[key]
    if request.method == "POST":
        try:
            db.session.execute(table.delete().where(table.c.id == detail_id, table.c.boiler_unit_id == unit_id))
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return {"message": "Удаление невозможно. У записи есть связанные данные.",
                    "references": deletion_references(table, detail_id)}, 409
        return {"message": "Запись удалена."}
    return render_template(
        "facilities/unit_delete.html", house=db.session.get(BoilerHouse, house_id), row=unit,
        model=db.session.get(BoilerModel, unit.boiler_model_id), detail=record, kind=key,
        version=unit_version(record, table), parent_version=unit_version(vars(unit)),
    )


@facilities_bp.route("/boiler-houses/<int(signed=True):house_id>/units/<int(signed=True):unit_id>/delete",
                     methods=["GET", "POST"])
def delete_unit(house_id, unit_id):
    unit = current_unit(house_id, unit_id, request.form.get("version"))
    if request.method == "POST":
        try:
            db.session.delete(unit)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return {"message": "Удаление невозможно. У котлоагрегата есть связанные записи.",
                    "references": deletion_references(BoilerUnit.__table__, unit_id)}, 409
        return {"message": "Котлоагрегат удалён."}
    model = db.session.get(BoilerModel, unit.boiler_model_id)
    return render_template("facilities/unit_delete.html", house=db.session.get(BoilerHouse, house_id),
                           row=unit, model=model, version=unit_version(vars(unit)))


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
    changes = request.form.getlist("unit_changes")
    if changes and house_id is None:
        abort(400)
    pending, error = prepare_units(house_id, changes)
    if error:
        return error, 422
    matches = object_matches(BoilerHouse.__table__, [{**vars(house), **values}]) if values else []
    matches.extend(object_matches(BoilerUnit.__table__, [
        {**vars(unit), **fields} for unit, fields, _ in pending if fields
    ]))
    for unit, _, details in pending:
        for key, records in details.items():
            if unit.id is not None or len(records) > 1:
                matches.extend(object_matches(DETAIL_TABLES[key], records))
    confirmation = confirmation_required(matches)
    if confirmation:
        return {
            "duplicate_confirmation": confirmation,
            "comparison": render_template("duplicates.html", matches=matches),
        }, 409
    for unit, fields, _ in pending:
        for key, value in fields.items():
            setattr(unit, key, value)
        db.session.add(unit)
    for key, value in values.items():
        setattr(house, key, value)
    db.session.add(house)
    try:
        db.session.flush()
        for unit, _, details in pending:
            for key, records in details.items():
                table = DETAIL_TABLES[key]
                additions = []
                for record in records:
                    if "id" in record:
                        stmt = table.update().where(table.c.id == record["id"], table.c.boiler_unit_id == unit.id)
                        db.session.execute(stmt.values({c.name: record[c.name] for c in DETAIL_COLUMNS[key]}))
                    else:
                        additions.append({**record, "boiler_unit_id": unit.id})
                if additions:
                    db.session.execute(table.insert(), additions)
        result = {
            "url": url_for("facilities.general", house_id=house.id),
            "units_url": url_for("facilities.units", house_id=house.id),
            "saved_unit_ids": [unit.id for unit, _, _ in pending],
            "name": house.name,
            "message": "Котельная добавлена." if house_id is None else "Изменения сохранены.",
        }
        db.session.commit()
    except (IntegrityError, DataError):
        db.session.rollback()
        if pending:
            return {"message": "Не удалось сохранить изменения. Проверьте данные котельной и котлоагрегатов."}, 422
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
        return {"message": "Удаление невозможно. У котельной есть связанные записи.",
                "references": deletion_references(BoilerHouse.__table__, house_id)}, 409
    return {
        "message": "Котельная удалена.",
        "url": url_for("facilities.enterprise_general", enterprise_id=enterprise_id),
        "has_houses": has_houses,
    }
