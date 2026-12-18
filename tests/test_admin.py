import re
import unittest
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

import sqlalchemy as sa
from werkzeug.http import parse_options_header

from app import create_app, db
from app.models import Document
from app.routes.admin_labels import LABELS, TITLES


class TestConfig:
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SECRET_KEY = "test-only"


class AdminTest(unittest.TestCase):
    def setUp(self):
        app = create_app(TestConfig)
        context = app.app_context()
        context.push()
        self.addCleanup(context.pop)
        db.session.execute(sa.text("PRAGMA foreign_keys=ON"))
        db.create_all()
        self.client = app.test_client()
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        form = self.client.get("/admin/meter_types/new").get_data(as_text=True)
        self.token = re.search(r'name="csrf_token" value="([^"]+)"', form)[1]

    def post(self, url, **fields):
        return self.client.post(url, data={"csrf_token": self.token, **fields})

    def test_csrf_rejects_invalid_expired_and_other_session_tokens(self):
        path = "/admin/meter_types/new"
        data = {"name": "Проверка", "csrf_token": self.token}
        app = self.client.application
        other = app.test_client()
        with app.app_context():
            other.get(path)
        response = other.post(path, data=data)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Действие не выполнено", response.get_data(as_text=True))
        with patch.dict(app.config, WTF_CSRF_TIME_LIMIT=-1):
            expired = self.client.post(path + "?fragment=1", data=data)
        self.assertEqual(expired.status_code, 400)
        self.assertIn("обновите страницу", expired.json["message"])
        invalid = self.client.post(path + "?related=1", data={**data, "csrf_token": "invalid"})
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(self.client.get("/admin/meter_types/data").json["total"], 0)
        self.assertEqual(self.client.post(path, data=data).status_code, 302)
        for action in ("edit", "delete"):
            url = f"/admin/meter_types/1/{action}?fragment=1"
            self.assertEqual(self.client.post(url, data={"name": "Другое"}).status_code, 400)
            self.assertIn(b'name="csrf_token"', self.client.get(url).data)
        self.assertIn("Проверка", self.client.get("/admin/meter_types/data").json["html"])

    def test_field_hints(self):
        page = self.client.get("/admin/boiler_models/new").get_data(as_text=True)
        self.assertIn('aria-describedby="hint-power"', page)
        self.assertIn('id="hint-power"', page)
        self.assertIn("До 3 знаков после запятой", page)
        self.assertIn("Например, 12,75", page)
        invalid = self.post("/admin/boiler_models/new?fragment=1", brand="Модель", power="1,2345")
        self.assertIn(b'aria-describedby="error-power"', invalid.data)
        self.assertIn(b'id="error-power"', invalid.data)
        self.assertIn("искать по названию или коду", self.client.get("/admin/meters/new").get_data(as_text=True))

    def test_workspace_catalog(self):
        page = self.client.get("/").get_data(as_text=True)
        for name, title in TITLES.items():
            self.assertIn(f'href="/admin/{name}/"', page)
            self.assertIn(f'data-label="{title}"', page)
        self.assertIn("АРМ ПТО", self.client.get("/about").get_data(as_text=True))
        remote = self.client.get("/", environ_overrides={"REMOTE_ADDR": "192.0.2.1"})
        self.assertEqual(remote.status_code, 200)
        self.assertNotIn(b'data-table=', remote.data)

    def test_schema(self):
        self.assertIn(b'href="/admin/schema/"', self.client.get("/admin/").data)
        remote = self.client.get("/admin/schema/", environ_overrides={"REMOTE_ADDR": "192.0.2.1"})
        self.assertEqual(remote.status_code, 403)
        page = self.client.get("/admin/schema/").get_data(as_text=True)
        for table in db.metadata.tables.values():
            self.assertIn(f'id="info-{table.name}"', page)
            self.assertIn(f'href="/admin/{table.name}/"', page)
            for fk in table.foreign_keys:
                self.assertIn(f'<title>{table.name}.{fk.parent.name} → {fk.target_fullname}</title>', page)

    def test_all_tables(self):
        self.assertEqual(set(db.metadata.tables), set(TITLES))
        for table in db.metadata.sorted_tables:
            with self.subTest(table=table.name):
                path = f"/admin/{table.name}/"
                form = self.client.get(path + "new")
                self.assertEqual(form.status_code, 200)
                html = form.get_data(as_text=True)
                data = {}
                for c in table.c:
                    self.assertIn(c.name, LABELS)
                    if c.info.get("read_only"):
                        self.assertNotIn(f'name="{c.name}"', html)
                        continue
                    if c.identity:
                        continue
                    self.assertEqual(html.count(f'name="{c.name}"'), 1)
                    if isinstance(c.type, sa.LargeBinary):
                        value = (BytesIO(b"first"), "original.bin")
                    elif isinstance(c.type, sa.DateTime):
                        value = "2026-01-02T03:04"
                    elif isinstance(c.type, sa.String):
                        value = "Пример"
                    elif isinstance(c.type, sa.Numeric):
                        value = "1,2"
                    else:
                        value = "1"
                    data[c.name] = value
                self.assertEqual(self.post(path + "new", **data).status_code, 302)
                self.assertEqual(self.client.get(path + "data?q=1").json["total"], 1)
                self.assertEqual(self.client.get(path + "1/edit").status_code, 200)
                self.assertEqual(self.client.get(path + "1/edit?fragment=1").status_code, 200)
                if "content" in data:
                    self.assertEqual(self.client.get(path + "1/download").data, b"first")
                    data["content"] = (BytesIO(b"second"), "replacement.bin")
                if "name" in data:
                    data["name"] = "Изменено"
                self.assertEqual(self.post(path + "1/edit", **data).status_code, 302)
                if "content" in data:
                    self.assertEqual(self.client.get(path + "1/download").data, b"second")
                if "name" in data:
                    self.assertIn("Изменено", self.client.get(path + "data").json["html"])
        for parent in db.metadata.tables.values():
            children = [table for table in db.metadata.tables.values()
                        if any(fk.column is parent.c.id for fk in table.foreign_keys)]
            if not children:
                continue
            with self.subTest(deleting=parent.name):
                result = self.post(f"/admin/{parent.name}/1/delete?fragment=1")
                self.assertEqual(result.status_code, 422)
                html = result.get_data(as_text=True)
                for child in children:
                    self.assertEqual(html.count(f'href="/admin/{child.name}/1/edit"'), 1)
                if parent.name == "measurement_units":
                    self.assertIn(LABELS["thermal_power_unit_id"], html)
                    self.assertIn(LABELS["electrical_power_unit_id"], html)
        blocked = self.post("/admin/enterprises/1/delete")
        self.assertIn(b'href="/admin/boiler_houses/1/edit"', blocked.data)
        self.assertEqual(db.session.scalar(sa.select(db.metadata.tables["enterprises"].c.id)), 1)
        for table in reversed(db.metadata.sorted_tables):
            path = f"/admin/{table.name}/1/delete"
            self.assertEqual(self.client.get(path).status_code, 200)
            self.assertEqual(self.client.get(path + "?fragment=1").status_code, 200)
            self.assertEqual(self.post(path).status_code, 302)
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_document_upload_and_replacement(self):
        path = "/admin/documents/"
        name = "Отчёт № 2.pdf"
        result = self.post(path + "new?related=1", content=(BytesIO(b"first"), name, "application/octet-stream"),
                           filename="wrong.txt", mime_type="text/plain")
        self.assertEqual(result.status_code, 201)
        self.assertIn(name, result.json["label"])
        self.assertIn(name, self.client.get(path + "data").json["html"])
        self.assertEqual(self.client.get(path + "data?mode=options&q=отчет").json["total"], 1)
        self.assertEqual(self.post(path + "1/edit", filename="wrong.txt", mime_type="text/plain").status_code, 302)
        response = self.client.get(path + "1/download")
        disposition, options = parse_options_header(response.headers["Content-Disposition"])
        self.assertEqual((disposition, options["filename"]), ("attachment", name))
        self.assertEqual((response.mimetype, response.data), ("application/pdf", b"first"))

        replacement = (BytesIO(b"second"), "folder/scan.png", "image/png")
        self.assertEqual(self.post(path + "1/edit", content=replacement).status_code, 302)
        response = self.client.get(path + "1/download")
        self.assertEqual(parse_options_header(response.headers["Content-Disposition"])[1]["filename"], "scan.png")
        self.assertEqual((response.mimetype, response.data), ("image/png", b"second"))

    def test_legacy_document_download(self):
        word_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        word = BytesIO()
        with ZipFile(word, "w") as archive:
            archive.writestr("[Content_Types].xml", f'<Override ContentType="{word_type}.main+xml"/>')
            archive.writestr("word/document.xml", "<document/>")
        for key, (content, extension, mime) in enumerate((
            (word.getvalue(), "docx", word_type),
            (b"%PDF-1.7", "pdf", "application/pdf"),
            (b"PK\x03\x04broken", "bin", "application/octet-stream"),
            (b"unknown", "bin", "application/octet-stream"),
        ), 1):
            with self.subTest(extension=extension):
                db.session.add(Document(id=key, content=content))
                db.session.commit()
                response = self.client.get(f"/admin/documents/{key}/download")
                self.assertEqual(response.headers["Content-Disposition"], f"attachment; filename=document-{key}.{extension}")
                self.assertEqual((response.mimetype, response.data), (mime, content))

    def test_fragment_crud(self):
        path = "/admin/meter_types/"
        new = path + "new?fragment=1"
        edit = path + "1/edit?fragment=1"
        delete = path + "1/delete?fragment=1"
        invalid = self.post(new, name=" ")
        self.assertEqual(invalid.status_code, 422)
        self.assertIn(b'aria-invalid="true"', invalid.data)
        self.assertNotIn(b"<html", invalid.data)
        self.assertEqual(self.post(new, name="First").json, {"message": "Запись сохранена."})
        self.assertIn(b'value="First"', self.client.get(edit).data)
        self.assertEqual(self.post(edit, name="Second").status_code, 200)
        self.assertIn("Second", self.client.get(path + "data").json["html"])
        self.post("/admin/meter_models/new?related=1", brand="Model", meter_type_id="1")
        blocked = self.post(delete)
        self.assertEqual(blocked.status_code, 422)
        self.assertIn(b'role="alert"', blocked.data)
        self.assertIn(b'href="/admin/meter_models/1/edit"', blocked.data)
        self.assertIn(b'Model', blocked.data)
        self.assertEqual(self.post("/admin/meter_models/1/delete?fragment=1").status_code, 200)
        self.assertEqual(self.post(delete).json, {"message": "Запись удалена."})
        self.assertEqual(self.client.get(path + "data").json["total"], 0)
        with self.client.session_transaction() as session:
            self.assertNotIn("_flashes", session)

    def test_paged_deletion_references(self):
        self.post("/admin/meter_types/new", name="Тип 1")
        self.post("/admin/meter_types/new", name="Тип 2")
        models = db.metadata.tables["meter_models"]
        db.session.execute(models.insert(), [
            {"id": i, "brand": f"<Модель {i}>", "meter_type_id": 1 if i <= 52 else 2}
            for i in range(1, 54)
        ])
        db.session.commit()
        page = self.post("/admin/meter_types/1/delete?fragment=1").get_data(as_text=True)
        self.assertEqual(page.count('data-reference="meter_models"'), 50)
        self.assertIn("&lt;Модель 1&gt;", page)
        path = re.search(r'data-more-references="([^"]+)"', page)[1]
        more = self.client.get(path).get_data(as_text=True)
        self.assertIn('href="/admin/meter_models/51/edit"', more)
        self.assertIn('href="/admin/meter_models/52/edit"', more)
        self.assertNotIn('href="/admin/meter_models/53/edit"', more)
        self.assertNotIn('data-more-references', more)
        self.assertEqual(self.client.get(path.replace("meter_models", "pumps")).status_code, 404)
        self.assertEqual(self.client.get(path, environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code, 403)

    def test_related_records(self):
        page = self.client.get("/admin/meters/new")
        self.assertIn(b'data-url="/admin/meter_models/new?related=1"', page.data)
        self.assertEqual(page.data.count(b'class="add-related"'), 1)
        self.assertEqual(page.data.count(b'class="choice-trigger"'), 2)
        url = "/admin/meter_models/new?related=1"
        dialog = self.client.get(url)
        self.assertIn(b'data-url="/admin/meter_types/new?related=1"', dialog.data)
        self.assertNotIn(b"<nav>", dialog.data)
        self.assertNotIn(b'class="add-related"', dialog.data)
        self.assertNotIn(b'class="pager', dialog.data)
        invalid = self.post(url, brand="Модель")
        self.assertEqual(invalid.status_code, 422)
        self.assertIn('value="Модель"', invalid.get_data(as_text=True))
        category = self.post("/admin/meter_types/new?related=1", name="Счётчик")
        self.assertEqual(category.status_code, 201)
        model = self.post(url, brand="Модель", meter_type_id=category.json["code"])
        self.assertEqual(model.status_code, 201)
        self.assertEqual(model.json, {"code": "1", "label": "№ 1 · Модель"})
        self.assertNotIn(model.json["label"], self.client.get("/admin/meters/new").get_data(as_text=True))
        self.assertEqual(self.client.get("/admin/meter_models/data?mode=options").json["options"],
                         [["1", model.json["label"]]])

    def test_related_name_link(self):
        self.post("/admin/meter_types/new", name="Счётчик <А>")
        self.post("/admin/meter_models/new", brand="Модель", meter_type_id="1")
        result = self.client.get("/admin/meter_models/data", query_string={"q": "Счётчик"}).json
        self.assertEqual(result["total"], 1)
        self.assertIn('data-record href="/admin/meter_types/1/edit"', result["html"])
        self.assertIn('title="№ 1">Счётчик &lt;А&gt;</a>', result["html"])

    def test_boiler_unit_options(self):
        self.post("/admin/agencies/new", id="1", number="1", name="Ведомство",
                  use_short_name="0")
        self.post("/admin/territories/new", id="1", name="Территория", number="1",
                  city_code="1", district_code="1", secondary_city_code="1",
                  secondary_district_code="1", is_regionally_subordinate="0",
                  tracks_thermal_energy="0")
        self.post("/admin/enterprises/new", id="1", name="Тест", is_selected="1",
                  territory_id="1", agency_id="1")
        self.post("/admin/boiler_houses/new", enterprise_id="1", name="Озёрная")
        self.post("/admin/boiler_models/new", brand="КВ-12", power="12")
        self.post("/admin/boiler_types/new", name="Водогрейный")
        self.post("/admin/boiler_units/new", boiler_house_id="1", boiler_model_id="1",
                  boiler_type_id="1", inventory_number="ИНВ-45", registration_number="РЕГ-89")
        label = "№ 1 · Озёрная · КВ-12 · Водогрейный · ИНВ-45 · РЕГ-89"
        for query in ("озерная", "кв-12", "водогрейный", "ИНВ-45", "РЕГ-89", "№ 1",
                      "кв озёрная", label, "озёрная паровой"):
            with self.subTest(query=query):
                result = self.client.get("/admin/boiler_units/data",
                                         query_string={"mode": "options", "q": query}).json
                self.assertEqual(result["options"], [] if query == "озёрная паровой" else [["1", label]])
        form = self.post("/admin/boiler_fuels/new?fragment=1", boiler_unit_id="1")
        self.assertIn(label, form.get_data(as_text=True))
        self.post("/admin/energy_resource_types/new", name="Газ", unit="м³",
                  coal_equivalent_factor="1", standard_unit="м³",
                  standard_unit_conversion_factor="1", is_boiler_furnace_fuel="1", is_local="0")
        self.post("/admin/boiler_fuels/new", boiler_unit_id="1", fuel_type_id="1", is_primary="1")
        result = self.client.get("/admin/boiler_fuels/data", query_string={"q": "КВ-12"}).json
        self.assertEqual(result["total"], 1)
        self.assertIn('data-record href="/admin/boiler_units/1/edit"', result["html"])
        self.assertIn(f'>{label}</a>', result["html"])

    def test_choice_search(self):
        types = db.metadata.tables["meter_types"]
        db.session.execute(types.insert(), [{"name": "Счётчик тепла"}, {"name": "Счетчик воды"},
                                            {"name": "Расходомер 10%"}, {"name": "Счётчик № 1"}])
        db.session.commit()

        def find(query):
            response = self.client.get("/admin/meter_types/data", query_string={"mode": "options", "q": query})
            return [code for code, _ in response.json["options"]]

        self.assertEqual(find("сЧетЧик теп"), ["1"])
        self.assertEqual(find("№ 2"), ["2"])
        self.assertEqual(find("№ 1 · Счётчик тепла"), ["1"])
        self.assertEqual(find("%"), ["3"])
        self.assertEqual(find("неизвестный"), [])

    def test_sort_related_names(self):
        for name in ("Янтарь", "Алмаз"):
            self.post("/admin/meter_types/new", name=name)
        for key in ("1", "2"):
            self.post("/admin/meter_models/new", brand="Модель", meter_type_id=key)
        url = "/admin/meter_models/data?sort=meter_type_id&q=Модель"
        asc = self.client.get(url + "&dir=asc").json["html"]
        desc = self.client.get(url + "&dir=desc").json["html"]
        self.assertLess(asc.index("Алмаз"), asc.index("Янтарь"))
        self.assertLess(desc.index("Янтарь"), desc.index("Алмаз"))
        self.assertIn('aria-sort="ascending"', asc)
        self.assertIn('aria-sort="descending"', desc)
        self.assertEqual(self.client.get(url + "&dir=bad").status_code, 400)
        self.assertEqual(self.client.get("/admin/documents/data?sort=content").status_code, 400)

    def test_pagination(self):
        types = db.metadata.tables["meter_types"]
        db.session.execute(types.insert(), [{"name": f"Type {i:03}"} for i in range(213)])
        db.session.commit()
        url = "/admin/meter_types/data"
        second = self.client.get(url + "?sort=name&dir=asc&page=2").json["html"]
        self.assertLess(second.index("Type 050"), second.index("Type 099"))
        self.assertNotIn("Type 049", second)
        self.assertNotIn(b"Type 212", self.client.get("/admin/meter_types/").data)
        for size in (50, 100, 200):
            page = self.client.get(url, query_string={"size": size}).json
            self.assertEqual(page["html"].count('class="actions"'), size)
            self.assertEqual(page["total"], 213)
            last = self.client.get(url + f"?mode=options&size={size}&page=999").json
            self.assertEqual(last["page"], last["pages"])
            self.assertEqual(len(last["options"]), 13)
            self.assertEqual(last["options"][-1][1], "№ 213 · Type 212")
        self.assertEqual(self.client.get(url + "?size=5000").status_code, 400)
        self.assertEqual(self.client.get(url + "?q=Type+21&mode=options").json["total"], 3)

    def test_guards(self):
        self.assertEqual(self.client.get("/admin/alembic_version/").status_code, 404)
        self.assertEqual(self.client.get("/admin/", environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code, 403)
        self.assertEqual(self.client.post("/admin/pumps/new").status_code, 400)
        for power in ("NaN", "1.2222", "10000000", ""):
            response = self.post("/admin/boiler_models/new", brand="Модель", power=power)
            self.assertEqual(response.status_code, 422)
        self.assertEqual(self.post("/admin/organizations/new", name="  ").status_code, 422)
