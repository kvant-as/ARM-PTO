"""Duplicate checks shared by the facilities page and the administration forms."""

import json
from datetime import datetime
from hashlib import sha256

import sqlalchemy as sa
from flask import current_app, request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.extensions import db
from app.models.duplicate_keys import CATALOG_KEYS, postgres_key
from app.routes.admin_labels import LABELS, TITLES


PARENT_KEYS = {
    "enterprises": "territory_id",
    "boiler_houses": "enterprise_id",
    "boiler_flushes": "boiler_unit_id",
    "boiler_performance_tests": "boiler_unit_id",
    "energy_resource_types": "energy_type_id",
}
OBJECT_KEYS = {
    "enterprises": ("name", "territory_id", "address"),
    "energy_resource_types": ("name", "unit", "energy_type_id"),
    "boiler_flushes": ("boiler_unit_id", "flushed_at", "organization_id", "reagent_id"),
    "boiler_performance_tests": ("boiler_unit_id", "conducted_at", "organization_id"),
    "boiler_houses": ("name", "registration_number", "address"),
    "boiler_units": ("boiler_model_id", "boiler_type_id", "commissioning_year",
                     "inventory_number", "registration_number"),
    "pumps": ("pump_model_id", "pump_type_id", "installed_power", "pump_count", "has_drive", "drive_count"),
    "meters": ("meter_model_id", "verified_at", "quantity"),
    "heat_network_segments": ("number", "length", "pipe_diameter", "installation_type_id", "insulation_type_id"),
}
COMPARISON_DETAILS = {
    "enterprises": ("agency_id",),
    "energy_resource_types": ("standard_unit", "coal_equivalent_factor", "standard_unit_conversion_factor"),
    "boiler_flushes": ("is_boiler_flush",),
    "boiler_performance_tests": ("test_fuel_consumption", "actual_fuel_consumption"),
}


def normalized(value):
    if isinstance(value, str):
        return " ".join(value.lower().split()) or None
    return value


def catalog_conflict(table, row, values):
    keys = CATALOG_KEYS.get(table.name)
    if not keys or not values:
        return None
    if row and all(k in row and normalized(row[k]) == normalized(values[k]) for k in keys):
        return None
    stmt = sa.select(table.c.id)
    if row:
        stmt = stmt.where(table.c.id != row["id"])
    for key in keys:
        column = table.c[key]
        value = values[key]
        if isinstance(column.type, sa.String):
            value = normalized(value) or ""
            if db.engine.dialect.name == "sqlite":
                conn = db.session.connection().connection.driver_connection
                conn.create_function("normalized_key", 1, lambda s: normalized(s) or "")
                column = sa.func.normalized_key(column)
            else:
                column = postgres_key(column)
        elif isinstance(column.type, sa.LargeBinary) and db.engine.dialect.name == "postgresql":
            column = postgres_key(column)
            value = sha256(value).digest()
        stmt = stmt.where(column == value)
    found = db.session.scalar(stmt.order_by(table.c.id).limit(1))
    if found is None:
        return None
    if table.name == "documents":
        return f"Файл с таким содержимым уже сохранён как документ № {found}."
    if table.name == "boiler_fuels":
        return f"Для котлоагрегата уже есть запись № {found} с этим топливом и тем же признаком основного топлива."
    return f"В справочнике уже есть запись № {found} с такими данными. Используйте существующую запись."


def match_reason(name, left, right):
    def same(key):
        return left[key] is not None and left[key] == right[key]

    if name == "boiler_houses":
        if same("registration_number"):
            return "Совпадает регистрационный номер"
        if same("name"):
            return "Совпадает название в пределах предприятия"
    elif name == "boiler_units":
        if same("inventory_number"):
            return "Совпадает инвентарный номер"
        if same("registration_number"):
            return "Совпадает регистрационный номер"
        # Two numbered units of the same model can be distinct physical assets.
        for key in ("inventory_number", "registration_number"):
            if left[key] and right[key] and left[key] != right[key]:
                return None
        if (same("boiler_model_id") and same("boiler_type_id")
                and left["commissioning_year"] == right["commissioning_year"]):
            return "Совпадают марка, тип и год ввода" if same("commissioning_year") else "Совпадают марка и тип"
    elif left == right:
        return {
            "enterprises": "Совпадают название, территория и адрес",
            "energy_resource_types": "Совпадают название, единица измерения и вид энергии",
            "boiler_flushes": "Совпадают котлоагрегат, дата, организация и реагент",
            "boiler_performance_tests": "Совпадают котлоагрегат, дата и организация",
        }.get(name, "Совпадают все характеристики")
    return None


def object_matches(table, candidates, *, draft_keys=()):
    """Compare final values, including rows created or changed together."""
    name = table.name
    keys = OBJECT_KEYS.get(name)
    if not keys or not candidates:
        return []
    parent = PARENT_KEYS.get(name, "boiler_house_id")
    parent_id = candidates[0][parent]
    parent_key = next(iter(table.c[parent].foreign_keys)).column
    # Serialize checks for records with the same parent until the caller commits.
    if parent_id is None and db.engine.dialect.name == "postgresql":
        # A resource without an energy type has no parent row to lock.
        db.session.execute(sa.text("SELECT pg_advisory_xact_lock(hashtext(:scope))"), {"scope": name})
    else:
        db.session.execute(sa.select(parent_key).where(parent_key == parent_id).with_for_update(key_share=True))
    fields = keys + COMPARISON_DETAILS.get(name, ())
    stmt = sa.select(table.c.id, *(table.c[k] for k in fields)).where(table.c[parent] == parent_id)
    existing = {r.id: r._mapping for r in db.session.execute(stmt.order_by(table.c.id))}

    def identity(row):
        result = {key: normalized(row.get(key)) for key in keys}
        for date_key in ("flushed_at", "conducted_at"):
            if date_key in result:
                result[date_key] = result[date_key].date()
        return result

    changed = [r for r in candidates if r.get("id") not in existing or
               identity(r) != identity(existing[r["id"]])]
    for row in changed:
        existing.pop(row.get("id"), None)
    others = [(f"Запись № {key}", row, identity(row)) for key, row in existing.items()]
    matches = []
    for index, row in enumerate(changed, 1):
        title = f"Изменение № {row['id']}" if row.get("id") is not None else f"Новая запись {index}"
        current = identity(row)
        for label, other, previous in others:
            reason = match_reason(name, current, previous)
            if reason:
                matches.append((reason, title, row, label, other))
        others.append((title, row, current))
    if not matches:
        return []

    # Resolve each directory in one query, not one query per comparison.
    options = {}
    for key in fields:
        if not table.c[key].foreign_keys or key == "boiler_unit_id":
            continue
        target = next(iter(table.c[key].foreign_keys)).column.table
        field = target.c.brand if "brand" in target.c else target.c.name
        ids = {r[key] for match in matches for r in (match[2], match[4]) if r.get(key) is not None}
        options[key] = dict(db.session.execute(sa.select(target.c.id, field).where(target.c.id.in_(ids))).all())

    def display(key, row):
        value = row.get(key)
        if value is None or value == "":
            return "—"
        if key == "boiler_unit_id":
            return f"№ {value}"
        if key in options:
            # Sequence values may change when a confirmation rolls back the first submission.
            target = next(iter(table.c[key].foreign_keys)).column.table
            if (target.name, value) in draft_keys:
                return f"{options[key].get(value, '')} · Новая запись"
            return f"{options[key].get(value, '')} · № {value}"
        if isinstance(value, bool):
            return "Да" if value else "Нет"
        if isinstance(value, datetime):
            return value.strftime("%d.%m.%Y %H:%M:%S")
        return str(value)

    return [
        dict(section=TITLES[name], reason=reason, current=title, other=label,
             fields=[(LABELS[k], display(k, other), display(k, row)) for k in fields])
        for reason, title, row, label, other in matches
    ]


def confirmation_required(matches):
    if not matches:
        return None
    # An acknowledgement applies only to the same submission and the same matches.
    payload = {key: request.form.getlist(key) for key in request.form
               if key not in ("csrf_token", "duplicate_confirmation")}
    snapshot = json.dumps([request.path, payload, matches], sort_keys=True, ensure_ascii=False)
    digest = sha256(snapshot.encode()).hexdigest()
    signer = URLSafeTimedSerializer(current_app.secret_key, salt="duplicate-confirmation")
    try:
        if signer.loads(request.form.get("duplicate_confirmation", ""), max_age=600) == digest:
            return None
    except BadSignature:
        pass
    return signer.dumps(digest)
