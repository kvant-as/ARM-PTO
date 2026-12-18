"""Find direct references after the database rejects a deletion."""

import sqlalchemy as sa
from flask import abort, render_template

from app.extensions import db
from app.routes.admin_labels import LABELS, TITLES


PAGE_SIZE = 50
SUMMARY_FIELDS = {
    "boiler_units": ("boiler_model_id", "inventory_number", "registration_number", "boiler_house_id"),
    "boiler_fuels": ("fuel_type_id", "is_primary", "boiler_unit_id"),
    "boiler_performance_tests": ("conducted_at", "organization_id", "boiler_unit_id"),
    "boiler_flushes": ("flushed_at", "organization_id", "reagent_id", "boiler_unit_id"),
    "pumps": ("pump_model_id", "pump_type_id", "boiler_house_id"),
    "meters": ("meter_model_id", "verified_at", "boiler_house_id"),
    "heat_network_segments": ("number", "boiler_house_id"),
}


def reference_columns(parent, child):
    return [c for c in child.c if any(fk.column is parent.c.id for fk in c.foreign_keys)]


def reference_page(key, child, columns, after=None, excluded=()):
    # A row referencing the same parent via two fields must appear only once.
    stmt = sa.select(child.c.id, *columns, sa.func.count().over().label("total")).where(
        sa.or_(*(c == key for c in columns)))
    if after is not None:
        stmt = stmt.where(child.c.id > after)
    if excluded:
        stmt = stmt.where(child.c.id.not_in(excluded))
    fields = []
    for name in SUMMARY_FIELDS.get(child.name, ("name", "brand", "address")):
        if name not in child.c or any(c.name == name for c in columns):
            continue
        column = child.c[name]
        fields.append(column)
        if column.foreign_keys:
            target = next(iter(column.foreign_keys)).column.table
            label = target.c.get("name", target.c.get("brand"))
            if label is not None:
                stmt = stmt.outerjoin(target, column == target.c.id).add_columns(label.label(name + "_label"))
        stmt = stmt.add_columns(column)

    rows = db.session.execute(stmt.order_by(child.c.id).limit(PAGE_SIZE)).mappings().all()
    if not rows:
        return None
    records = []
    for row in rows:
        parts = []
        for column in fields:
            name = column.name
            value = row[name]
            if value is None or value == "":
                continue
            if column.foreign_keys:
                value = row.get(name + "_label") or f"{LABELS[name]} № {value}"
            elif isinstance(column.type, sa.DateTime):
                value = value.strftime("%d.%m.%Y")
            elif name == "is_primary":
                value = "Основное" if value else "Не основное"
            elif name in ("inventory_number", "registration_number"):
                value = ("Инв. " if name == "inventory_number" else "Рег. ") + value
            parts.append(str(value))
        if len(columns) > 1:
            parts.extend(LABELS[c.name] for c in columns if row[c.name] == key)
        records.append((row.id, " · ".join(parts)))
    return dict(name=child.name, title=TITLES[child.name], total=rows[0].total, records=records,
                remaining=rows[0].total - len(rows))


def deletion_references(parent, key, excluded=None):
    groups = []
    for name in TITLES:
        child = db.metadata.tables[name]
        columns = reference_columns(parent, child)
        if columns:
            page = reference_page(key, child, columns, excluded=(excluded or {}).get(name, ()))
            if page:
                groups.append(page)
    if not groups:
        return ""
    return render_template("references.html", parent=parent.name, key=key, groups=groups,
                           total=sum(group["total"] for group in groups))


def more_references(parent, key, child, after):
    columns = reference_columns(parent, child)
    if not columns or not -(2**63) <= after < 2**63:
        abort(404)
    group = reference_page(key, child, columns, after)
    return render_template("reference_rows.html", parent=parent.name, key=key, group=group) if group else ""
