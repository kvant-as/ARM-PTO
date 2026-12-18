"""Resolve catalog entries referenced by the current facilities draft."""
import json

import sqlalchemy as sa
from flask import abort, request

from app.document_files import document_values
from app.extensions import db
from app.routes.admin import parse_value
from app.routes.admin_labels import LABELS
from app.routes.duplicates import catalog_conflict, object_matches


class CatalogDrafts:
    def __init__(self):
        self.created = {}
        self.matches = []

    def value(self, column, data):
        if not column.foreign_keys:
            return parse_value(column, data)
        target = next(iter(column.foreign_keys)).column
        raw = data.get(column.name, "")
        if raw.startswith("draft-"):
            return self.create(target.table, raw)
        value = parse_value(column, data)
        if value is not None and db.session.scalar(sa.select(target).where(target == value)) is None:
            raise ValueError("запись не найдена, выберите другую")
        return value

    def create(self, table, code):
        # The target always comes from a permitted field's foreign key, never
        # from a client-supplied table name. Unused drafts are never inserted.
        if code in self.created:
            name, key = self.created[code]
            if name != table.name:
                abort(400)
            return key
        try:
            data = json.loads(request.form[code])
        except ValueError:
            abort(400)
        if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
            abort(400)
        values = {}
        for column in table.c:
            if column.primary_key or column.info.get("read_only"):
                continue
            if isinstance(column.type, sa.LargeBinary):
                upload = request.files.get(code)
                if not upload:
                    raise ValueError("выберите файл")
                values.update(document_values(upload))
                continue
            try:
                values[column.name] = self.value(column, data)
            except ValueError as exc:
                raise ValueError(f"{LABELS[column.name]} — {exc}") from exc
        conflict = catalog_conflict(table, None, values)
        if conflict:
            raise ValueError(conflict.rstrip("."))
        self.matches.extend(object_matches(table, [values], draft_keys=self.created.values()))
        key = db.session.execute(table.insert().values(**values)).inserted_primary_key[0]
        self.created[code] = (table.name, key)
        return key
