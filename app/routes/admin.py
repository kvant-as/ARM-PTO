import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from urllib.parse import urlsplit

import sqlalchemy as sa
from flask import (
    Blueprint, abort, flash, redirect, render_template, request, send_file,
    url_for,
)
from sqlalchemy.exc import DataError, IntegrityError

from app.document_files import BINARY, document_values, legacy_format
from app.extensions import db
from app.routes.admin_labels import LABELS, TABLES, TITLES, field_placeholder, form_sections
from app.routes.duplicates import catalog_conflict, confirmation_required, object_matches
from app.routes.references import deletion_references, more_references

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
LOCAL = {"127.0.0.1", "::1"}


def is_local_request():
    return request.remote_addr in LOCAL and urlsplit(request.host_url).hostname in LOCAL | {"localhost"}


@admin_bp.before_request
def protect_admin():
    if not is_local_request():
        abort(403, "Администрирование доступно только на локальном компьютере.")


@admin_bp.after_request
def private_response(response):
    response.cache_control.no_store = True
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def table_for(name):
    if name not in TITLES:
        abort(404)
    return db.metadata.tables[name]


def get_row(table, key, *, only_id=False):
    try:
        value = int(key)
        if not -(2**63) <= value < 2**63:
            abort(404)
    except ValueError:
        abort(404)
    columns = [c for c in table.c if not isinstance(c.type, sa.LargeBinary)]
    if only_id:
        columns = [table.c.id]
    row = db.session.execute(sa.select(*columns).where(table.c.id == value)).mappings().first()
    if row is None:
        abort(404)
    return row


def field_type(column):
    if column.foreign_keys or isinstance(column.type, sa.Boolean):
        return "select"
    if isinstance(column.type, sa.LargeBinary):
        return "file"
    if isinstance(column.type, sa.DateTime):
        return "datetime-local"
    if isinstance(column.type, sa.Integer):
        return "integer"
    if isinstance(column.type, sa.Numeric):
        return "decimal"
    return "textarea" if column.name == "notes" else "text"


def boiler_unit_details(unit):
    house = table_for("boiler_houses")
    model = table_for("boiler_models")
    kind = table_for("boiler_types")
    source = unit.outerjoin(house).outerjoin(model).outerjoin(kind)
    fields = [house.c.name, model.c.brand, kind.c.name,
              unit.c.inventory_number, unit.c.registration_number]
    return source, fields


def records_query(table, sort, direction):
    columns = [c for c in table.c if not isinstance(c.type, sa.LargeBinary)]
    if sort not in {c.name for c in columns} or direction not in ("asc", "desc"):
        abort(400)
    order = [table.c[sort]]
    stmt = sa.select(*columns).select_from(table)
    for column in columns:
        if not column.foreign_keys:
            continue
        reference = next(iter(column.foreign_keys)).column
        target = reference.table.alias()
        if reference.table.name == "boiler_units":
            source, fields = boiler_unit_details(target)
            if column.name == sort:
                order = fields
            label = "№ " + sa.cast(column, sa.String)
            for field in fields:
                value = sa.func.nullif(sa.func.trim(field), "")
                label = label + sa.func.coalesce(" · " + value, "")
            stmt = stmt.outerjoin(source, column == target.c.id)
            stmt = stmt.add_columns(label.label(column.name + "_label"))
            continue
        names = [sa.func.nullif(sa.func.trim(target.c[key]), "")
                 for key in ("name", "brand", "filename", "inventory_number", "registration_number")
                 if key in target.c]
        if not names:
            continue
        label = sa.func.coalesce(*names) if len(names) > 1 else names[0]
        if column.name == sort:
            order = [label]
        stmt = stmt.outerjoin(target, column == target.c[reference.name])
        stmt = stmt.add_columns(label.label(column.name + "_label"))
    # Keep page boundaries stable when several rows share the same value.
    if sort != "id":
        order.append(table.c.id)
    ordering = sa.asc if direction == "asc" else sa.desc
    return stmt.order_by(*(ordering(field).nulls_last() for field in order))


def option_query(target):
    if target.name == "boiler_units":
        source, labels = boiler_unit_details(target)
        return sa.select(target.c.id, *labels).select_from(source).order_by(*labels, target.c.id)
    labels = [target.c[k] for k in ("name", "brand", "filename", "power", "inventory_number",
                                    "registration_number") if k in target.c]
    return sa.select(target.c.id, *labels).order_by(*labels, target.c.id)


def record_options(rows):
    return [(str(key), " · ".join([f"№ {key}", *(str(v) for v in values if v is not None)]))
            for key, *values in rows]


def selected_option(target, key):
    stmt = option_query(target).where(target.c.id == key)
    return record_options(db.session.execute(stmt))


def normalized_text(text):
    if db.engine.dialect.name == "sqlite":
        # SQLite's built-in lower() only handles ASCII.
        connection = db.session.connection().connection.driver_connection
        connection.create_function("unicode_lower", 1, str.lower)
        text = sa.func.unicode_lower(text)
    else:
        text = sa.func.lower(text)
    return sa.func.replace(text, "ё", "е")


def search_options(stmt, query, *, by_word=False):
    # Match the displayed code and label, including text copied from the picker.
    code = sa.cast(stmt.selected_columns.id, sa.String)
    number = re.match(r"^№\s*(-?\d+)\b", query)
    if number:
        stmt = stmt.where(code == number[1])
        query = query[number.end():]
    phrase = " ".join(query.lower().replace("ё", "е").replace("·", " ").split())
    if not phrase:
        return stmt
    text = code
    for column in list(stmt.selected_columns)[1:]:
        text = text + " " + sa.func.coalesce(sa.cast(column, sa.String), "")
    text = normalized_text(text)
    terms = phrase.split() if by_word else [phrase]
    return stmt.where(*(text.contains(term, autoescape=True) for term in terms))


def parse_value(column, values=None):
    raw = (request.form if values is None else values).get(column.name, "").strip()
    if not raw:
        if column.nullable:
            return None
        if column.foreign_keys:
            raise ValueError("выберите запись из списка или добавьте новую")
        if isinstance(column.type, sa.Boolean):
            raise ValueError("выберите «Да» или «Нет»")
        raise ValueError("заполните это поле")
    kind = column.type
    if isinstance(kind, sa.Boolean):
        if raw not in ("0", "1"):
            raise ValueError("выберите «Да» или «Нет»")
        return raw == "1"
    if isinstance(kind, sa.Integer):
        limit = 2**63 if isinstance(kind, sa.BigInteger) else 2**31
        if not re.fullmatch(r"-?[0-9]{1,19}", raw):
            raise ValueError("введите целое число без пробелов и запятых")
        if not -limit <= int(raw) < limit:
            raise ValueError("число вне допустимого диапазона")
        return int(raw)
    if isinstance(kind, sa.Numeric):
        try:
            number = Decimal(raw.replace(",", "."))
        except InvalidOperation:
            raise ValueError("введите число, например 12,5") from None
        if (not number.is_finite() or number.adjusted() >= kind.precision - kind.scale
                or number.as_tuple().exponent < -kind.scale):
            raise ValueError(f"максимум цифр до запятой — {kind.precision - kind.scale}, после — {kind.scale}")
        return number
    if isinstance(kind, sa.DateTime):
        try:
            date = datetime.fromisoformat(raw)
            if date.tzinfo is None:
                return date
        except ValueError:
            pass
        raise ValueError("проверьте дату и время")
    if kind.length and len(raw) > kind.length:
        raise ValueError(f"не более {kind.length} символов")
    if "\x00" in raw:
        raise ValueError("недопустимый символ")
    return raw


def display(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


@admin_bp.context_processor
def context():
    return dict(titles=TITLES, labels=LABELS, field_type=field_type, display=display,
                field_placeholder=field_placeholder, column_count=lambda name: len(table_for(name).c))


@admin_bp.get("/")
def index():
    return render_template("admin/index.html", groups=TABLES)


@admin_bp.get("/schema/")
def schema():
    tables = {name: table_for(name) for name in TITLES}
    links = []
    for name, table in tables.items():
        for column in table.columns:
            for fk in column.foreign_keys:
                links.append((name, column.name, fk.column.table.name, fk.column.name))
    return render_template("admin/schema.html", groups=TABLES, tables=tables,
                           links=links, dialect=db.engine.dialect)


@admin_bp.get("/<name>/")
def records(name):
    table_for(name)
    return render_template("admin/records.html", name=name)


@admin_bp.get("/<name>/data")
def data(name):
    table = table_for(name)
    choices = request.args.get("mode") == "options"
    size = request.args.get("size", 50, type=int)
    if size not in (50, 100, 200):
        abort(400)
    page = max(1, request.args.get("page", 1, type=int))
    query = request.args.get("q", "").strip()
    sort = request.args.get("sort", "id")
    direction = request.args.get("dir", "desc" if sort == "id" else "asc")
    stmt = option_query(table) if choices else records_query(table, sort, direction)
    if query and choices:
        stmt = search_options(stmt, query, by_word=name == "boiler_units")
    elif query:
        stmt = stmt.where(sa.or_(*(sa.cast(c, sa.String).icontains(query, autoescape=True)
                                   for c in stmt.selected_columns)))
    # Most lookups fit on one page. Only count larger or paged result sets.
    first = db.session.execute(stmt.limit(size + 1)).all() if choices and page == 1 else None
    if first is not None and len(first) <= size:
        total = len(first)
    else:
        total = db.session.scalar(sa.select(sa.func.count()).select_from(stmt.order_by(None).subquery()))
    pages = max(1, (total + size - 1) // size)
    page = min(page, pages)
    rows = first[:size] if first is not None else db.session.execute(stmt.limit(size).offset((page - 1) * size))
    result = dict(page=page, pages=pages, size=size, total=total)
    if choices:
        result["options"] = record_options(rows)
    else:
        result["html"] = render_template("admin/rows.html", name=name, columns=table.c,
                                         rows=rows.mappings().all(), q=query, sort=sort, direction=direction)
    return result


@admin_bp.route("/<name>/new", methods=["GET", "POST"])
@admin_bp.route("/<name>/<key>/edit", methods=["GET", "POST"])
def edit(name, key=None):
    table = table_for(name)
    related = key is None and request.args.get("related") == "1"
    if related and request.args.get("draft") == "1" and request.method == "POST":
        abort(400, "Черновик можно сохранить только вместе с технологическим объектом.")
    fragment = request.args.get("fragment") == "1"
    if key is not None and request.method == "GET" and not fragment:
        get_row(table, key, only_id=True)
        return render_template("admin/detail.html", name=name)
    row = get_row(table, key) if key is not None else {}
    columns = [c for c in table.c if not c.info.get("read_only")
               and (not c.primary_key or (not row and c.autoincrement is False))]
    errors = {}
    matches = []
    confirmation = None
    if request.method == "POST":
        values = {}
        for c in columns:
            if isinstance(c.type, sa.LargeBinary):
                upload = request.files.get(c.name)
                if upload:
                    try:
                        values.update(document_values(upload))
                    except ValueError as exc:
                        errors[c.name] = str(exc)
                elif not row:
                    errors[c.name] = "выберите файл"
                continue
            try:
                values[c.name] = parse_value(c)
            except ValueError as exc:
                errors[c.name] = str(exc)
        if not errors:
            conflict = catalog_conflict(table, row, values)
            if conflict:
                errors["form"] = conflict
            matches = object_matches(table, [{**row, **values, "id": row.get("id")}])
            confirmation = confirmation_required(matches)
        if not errors and not confirmation:
            try:
                if values:
                    statement = table.update().where(table.c.id == row["id"]) if row else table.insert()
                    result = db.session.execute(statement.values(**values))
                    if row and not result.rowcount:
                        abort(404)
                    if related:
                        code, label = selected_option(table, result.inserted_primary_key[0])[0]
                    db.session.commit()
                    if related:
                        return {"code": code, "label": label}, 201
                if fragment:
                    return {"message": "Запись сохранена."}
                flash("Запись сохранена.")
                return redirect(url_for("admin.records", name=name))
            except (IntegrityError, DataError):
                db.session.rollback()
                errors["form"] = (catalog_conflict(table, row, values) or
                                  "Проверьте уникальность кода, связанные записи и значения полей.")
    choices = {}
    for c in columns:
        if isinstance(c.type, sa.Boolean):
            choices[c.name] = [("1", "Да"), ("0", "Нет")]
        elif c.foreign_keys:
            target = next(iter(c.foreign_keys)).column.table
            value = values.get(c.name) if request.method == "POST" else row.get(c.name)
            choices[c.name] = selected_option(target, value) if value is not None else []
    return render_template("admin/edit.html", name=name, columns=columns, row=row, related=related,
                           sections=form_sections(name, columns), has_relations=any(c.foreign_keys for c in columns),
                           fragment=fragment, choices=choices, errors=errors, matches=matches,
                           confirmation=confirmation), 422 if errors or confirmation else 200


@admin_bp.get("/<name>/<key>/references/<child>/<int(signed=True):after>")
def references(name, key, child, after):
    parent = table_for(name)
    row = get_row(parent, key, only_id=True)
    return more_references(parent, row.id, table_for(child), after)


@admin_bp.route("/<name>/<key>/delete", methods=["GET", "POST"])
def delete(name, key):
    table = table_for(name)
    fragment = request.args.get("fragment") == "1"
    if request.method == "GET" and not fragment:
        get_row(table, key, only_id=True)
        return render_template("admin/detail.html", name=name)
    row = get_row(table, key)
    if request.method == "POST":
        try:
            result = db.session.execute(table.delete().where(table.c.id == row["id"]))
            if not result.rowcount:
                abort(404)
            db.session.commit()
            if fragment:
                return {"message": "Запись удалена."}
            flash("Запись удалена.")
        except IntegrityError:
            db.session.rollback()
            error = "Удаление невозможно. Сначала измените связанные записи."
            return render_template("admin/delete.html", name=name, row=row, error=error, fragment=fragment,
                                   references=deletion_references(table, row["id"])), 422
        return redirect(url_for("admin.records", name=name))
    return render_template("admin/delete.html", name=name, row=row, fragment=fragment)


@admin_bp.get("/documents/<int(signed=True):key>/download")
def download(key):
    table = table_for("documents")
    if not -(2**31) <= key < 2**31:
        abort(404)
    document = db.session.execute(sa.select(table).where(table.c.id == key)).first()
    if document is None:
        abort(404)
    filename, mime = document.filename, document.mime_type
    if not filename:
        extension, mime = legacy_format(document.content)
        filename = f"document-{key}.{extension}"
    return send_file(BytesIO(document.content), mimetype=mime or BINARY,
                     as_attachment=True, download_name=filename)
