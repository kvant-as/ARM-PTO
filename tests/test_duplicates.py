import json
import re
import unittest
from io import BytesIO

import sqlalchemy as sa

from app import create_app, db
from app.models import BoilerHouse, BoilerModel, BoilerType, BoilerUnit, Enterprise, PumpModel, PumpType
from app.models.duplicate_keys import CATALOG_KEYS
from app.routes.admin_labels import TITLES
from app.routes.duplicates import OBJECT_KEYS


class DuplicateTest(unittest.TestCase):
    def setUp(self):
        app = create_app(type("Config", (), dict(
            TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite://", SECRET_KEY="test-only",
        )))
        context = app.app_context()
        context.push()
        self.addCleanup(context.pop)
        db.create_all()
        self.client = app.test_client()
        db.session.add_all([
            Enterprise(id=i, name=f"Завод {i}", territory_id=1, agency_id=1, is_selected=True)
            for i in (1, 2)
        ] + [
            BoilerHouse(id=1, enterprise_id=1, name="Котельная №1", address="Лесная, 1"),
            BoilerModel(id=1, brand="ДЕ 25", power=10), BoilerType(id=1, name="Паровой"),
        ])
        db.session.commit()
        html = self.client.get("/facilities/boiler-houses/1/general").get_data(as_text=True)
        self.token = re.search('name="csrf_token" value="([^"]+)"', html)[1]
        self.version = re.search('name="version" value="([^"]+)"', html)[1]

    def post(self, url, **data):
        return self.client.post(url, data={"csrf_token": self.token, **data})

    def test_every_table_has_one_policy(self):
        self.assertEqual(set(CATALOG_KEYS) | set(OBJECT_KEYS), set(TITLES))
        self.assertFalse(set(CATALOG_KEYS) & set(OBJECT_KEYS))
        for name, keys in {**CATALOG_KEYS, **OBJECT_KEYS}.items():
            self.assertTrue(set(keys).issubset(db.metadata.tables[name].c.keys()))

    def test_strict_catalogs(self):
        for table, field, extra in [
            ("boiler_types", "name", {}), ("boiler_models", "brand", {"power": "5.5"}),
            ("burner_models", "brand", {"power": "5.5"}), ("measurement_units", "name", {}),
            ("meter_models", "brand", {"meter_type_id": "1"}),
            *((name, "name", {}) for name in (
                "organizations", "installation_locations", "installation_types", "insulation_types",
                "meter_types", "pump_types", "reagents", "energy_types",
            )),
            *((name, "brand", {"power": "5.5"}) for name in (
                "combustion_controller_models", "deaerator_models", "economizer_models",
                "fuel_oil_heater_models", "pump_models", "water_heater_models", "water_treatment_system_models",
            )),
        ]:
            path = f"/admin/{table}/new?related=1"
            original = self.post(path, **{field: "Тест А", **extra})
            self.assertEqual(original.status_code, 201)
            key = original.json["code"]
            rejected = self.post(path, **{field: " тест   А ", **extra})
            self.assertEqual(rejected.status_code, 422)
            self.assertIn(f"уже есть запись № {key}", rejected.get_data(as_text=True))
            edit = f"/admin/{table}/{key}/edit?fragment=1"
            self.assertEqual(self.post(edit, **{field: "ТЕСТ А", **extra}).status_code, 200)
        self.assertEqual(self.post("/admin/measurement_units/new", name="тест А", year=2020).status_code, 302)
        self.assertEqual(self.post("/admin/boiler_models/new", brand="тест А", power="6").status_code, 302)
        self.assertEqual(self.post("/admin/boiler_models/1/edit", brand="тест А", power="5,50").status_code, 422)

    def test_numeric_and_composite_keys(self):
        for table, fields, changed in (
            ("agencies", dict(id="1", number="1", name="А", use_short_name="0"), {"number": "2"}),
            ("territories", dict(id="1", number="1", name="А", city_code="1", district_code="1",
                                 secondary_city_code="0", secondary_district_code="0",
                                 is_regionally_subordinate="0", tracks_thermal_energy="0"),
             {"secondary_district_code": "1"}),
            ("boiler_fuels", dict(boiler_unit_id="1", fuel_type_id="1", is_primary="0"), {"is_primary": "1"}),
        ):
            with self.subTest(table=table):
                path = f"/admin/{table}/"
                self.assertEqual(self.post(path + "new", **fields).status_code, 302)
                other = {**fields, "id": "2", "name": "Б"} if "id" in fields else fields
                self.assertEqual(self.post(path + "new", **other).status_code, 422)
                self.assertEqual(self.post(path + "new", **{**fields, **changed, "id": "2"}).status_code, 302)
                self.assertEqual(self.post(path + "2/edit", **other).status_code, 422)

    def test_document_content_key(self):
        url = "/admin/documents/"
        self.assertEqual(self.post(url + "new", content=(BytesIO(b"abc"), "a.pdf")).status_code, 302)
        duplicate = self.post(url + "new?related=1", content=(BytesIO(b"abc"), "b.pdf"))
        self.assertEqual(duplicate.status_code, 422)
        self.assertIn("документ № 1", duplicate.get_data(as_text=True))
        self.assertEqual(self.post(url + "new", content=(BytesIO(b"xyz"), "a.pdf")).status_code, 302)
        self.assertEqual(self.post(url + "2/edit", content=(BytesIO(b"abc"), "a.pdf")).status_code, 422)
        self.assertEqual(self.post(url + "1/edit", content=(BytesIO(b"abc"), "b.pdf")).status_code, 302)
        self.assertEqual(self.post(url + "2/edit").status_code, 302)
        self.assertEqual(self.client.get(url + "2/download").data, b"xyz")

    def test_confirmation_for_additional_tables(self):
        for name, original, changed in (
            ("enterprises", dict(id="3", name="Имя А", territory_id="1", agency_id="1",
                                 address="ул. Новая", is_selected="1"),
             dict(id="4", name="имя   А", agency_id="2")),
            ("energy_resource_types", dict(name="Газ", unit="м3", standard_unit="м3",
                                           standard_unit_conversion_factor="1", coal_equivalent_factor="1",
                                           is_boiler_furnace_fuel="1", is_local="0"),
             dict(unit="М3", coal_equivalent_factor="2")),
            ("boiler_flushes", dict(boiler_unit_id="1", organization_id="1", reagent_id="1",
                                    flushed_at="2026-03-01T10:00", is_boiler_flush="1"),
             dict(flushed_at="2026-03-01T12:00", is_boiler_flush="0")),
            ("boiler_performance_tests", dict(boiler_unit_id="1", organization_id="1",
                                              conducted_at="2026-03-01T10:00",
                                              test_fuel_consumption="1", actual_fuel_consumption="1"),
             dict(conducted_at="2026-03-01T11:00", test_fuel_consumption="2")),
        ):
            with self.subTest(name=name):
                path = f"/admin/{name}/new?fragment=1"
                self.assertEqual(self.post(path, **original).status_code, 200)
                data = {**original, **changed}
                response = self.post(path, **data)
                self.assertEqual(response.status_code, 422)
                html = response.get_data(as_text=True)
                self.assertIn("Всё равно сохранить", html)
                token = re.search('name="duplicate_confirmation" value="([^"]+)"', html)[1]
                self.assertEqual(self.post(path, **data, duplicate_confirmation=token).status_code, 200)

    def test_house_confirmation_bound_to_submission_and_matches(self):
        path = "/facilities/enterprises/1/boiler-houses"
        values = {"name": "  КОТЕЛЬНАЯ    №1", "address": "Вторая, 2"}
        first = self.post(path, **values)
        self.assertEqual(first.status_code, 409)
        self.assertIn("Лесная, 1", first.json["comparison"])
        self.assertIn("Вторая, 2", first.json["comparison"])
        token = first.json["duplicate_confirmation"]
        different = self.post(path, **{**values, "address": "Другая"}, duplicate_confirmation=token)
        self.assertEqual(different.status_code, 409)
        self.assertEqual(db.session.scalar(sa.select(sa.func.count()).select_from(BoilerHouse)), 1)
        self.assertEqual(self.post(path, **values, duplicate_confirmation=token).status_code, 201)
        self.assertEqual(self.post(path, **values, duplicate_confirmation=token).status_code, 409)
        self.assertEqual(self.post(path.replace("/1/", "/2/"), **values).status_code, 201)

    def test_units_in_batch_and_atomic_rollback(self):
        url = "/facilities/boiler-houses/1/save"
        row = dict(boiler_model_id="1", boiler_type_id="1", commissioning_year="2000")
        changes = dict(version=self.version, address="Другая", unit_changes=[json.dumps(row)] * 2)
        response = self.post(url, **changes)
        self.assertEqual(response.status_code, 409)
        self.assertIn("ДЕ 25", response.json["comparison"])
        self.assertIn("Новая запись 2", response.json["comparison"])
        self.assertEqual(db.session.get(BoilerHouse, 1).address, "Лесная, 1")
        self.assertIsNone(db.session.scalar(sa.select(BoilerUnit)))
        accepted = self.post(url, **changes, duplicate_confirmation=response.json["duplicate_confirmation"])
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(db.session.scalar(sa.select(sa.func.count()).select_from(BoilerUnit)), 2)

    def test_edited_units_compared_in_final_state(self):
        for i in (1, 2):
            db.session.add(BoilerUnit(id=i, boiler_house_id=1, boiler_model_id=1, boiler_type_id=1,
                                      inventory_number=f"А-{i}", commissioning_year=1990))
        db.session.commit()
        url = "/facilities/boiler-houses/1/"
        html = self.client.get(url + "units").get_data(as_text=True)
        rows = [dict(id=key, version=version) for key, version in
                re.findall(r'data-unit="(\d+)" data-version="([^"]+)"', html)]
        def update(*edits):
            return self.post(url + "save", version=self.version,
                             unit_changes=[json.dumps({**r, **e}) for r, e in zip(rows, edits)])
        duplicate = update({"inventory_number": "а-2"})
        self.assertEqual(duplicate.status_code, 409)
        self.assertIn("инвентарный номер", duplicate.json["comparison"])
        swap = update({"inventory_number": "А-2"}, {"inventory_number": "А-1"})
        self.assertEqual(swap.status_code, 200)

    def test_admin_equipment_confirmation(self):
        db.session.add_all([PumpModel(id=1, brand="НАС", power=10), PumpType(id=1, name="Водяной")])
        db.session.commit()
        data = {"boiler_house_id": "1", "pump_model_id": "1", "pump_type_id": "1", "pump_count": "2"}
        path = "/admin/pumps/new?fragment=1"
        self.assertEqual(self.post(path, **data).status_code, 200)
        warning = self.post(path, **data)
        self.assertEqual(warning.status_code, 422)
        html = warning.get_data(as_text=True)
        self.assertIn("Всё равно сохранить", html)
        token = re.search('name="duplicate_confirmation" value="([^"]+)"', html)[1]
        self.assertEqual(self.post(path, **data, duplicate_confirmation=token).status_code, 200)
