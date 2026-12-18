import json
import re
import unittest
from decimal import Decimal
from io import BytesIO

import sqlalchemy as sa

from app import create_app, db
from app.models import (
    Agency, BoilerFlush, BoilerFuel, BoilerHouse, BoilerModel, BoilerPerformanceTest, BoilerType,
    BoilerUnit, BurnerModel, CombustionControllerModel, DeaeratorModel, Document, EconomizerModel,
    EnergyResourceType, Enterprise, FuelOilHeaterModel, HeatNetworkSegment, InstallationLocation,
    InstallationType, InsulationType, MeasurementUnit,
    Meter, MeterModel, MeterType, Organization, Pump, PumpModel, PumpType, Reagent, Territory,
    WaterHeaterModel, WaterTreatmentSystemModel,
)
from app.routes.facilities import PAGE_SIZE


class TestConfig:
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SECRET_KEY = "test-only"


class FacilitiesTest(unittest.TestCase):
    def setUp(self):
        app = create_app(TestConfig)
        context = app.app_context()
        context.push()
        self.addCleanup(context.pop)
        db.create_all()
        self.client = app.test_client()

    def enterprise(self, key, name, selected=True):
        db.session.add(Enterprise(
            id=key, name=name, is_selected=selected, territory_id=1, agency_id=1,
        ))

    def test_navigation_and_empty_state(self):
        self.assertIn(b'href="/facilities/"', self.client.get("/").data)
        page = self.client.get("/facilities/").get_data(as_text=True)
        self.assertIn("Нет предприятий с котельными", page)
        self.assertIn('role="switch"', page)
        self.assertEqual(page.count('role="tab"'), 10)
        self.assertEqual(page.count('role="tabpanel"'), 10)
        self.assertRegex(page, r'id="tab-heat-network" aria-controls="panel-heat-network"[^>]*>\s*Теплотрасса\s*</button>')
        self.assertIn('id="panel-heat-network" aria-labelledby="tab-heat-network" tabindex="0" hidden', page)
        self.assertEqual(page.count('class="button edit-mode"'), 4)
        for target in ("units-info", "panel-fuels panel-tests panel-flushes", "panel-pumps panel-meters",
                       "panel-heat_network_segments"):
            self.assertIn(f'aria-controls="{target}" aria-pressed="false"', page)
        for key in ("fuels", "tests", "flushes", "pumps", "meters"):
            self.assertIn(f'id="tab-{key}" aria-controls="panel-{key}"', page)
            self.assertIn(f'data-add-detail="{key}" disabled', page)
        for action in ("Обновить", "Сохранить"):
            self.assertRegex(page, f'<button id="[^"]+" type="button" class="[^"]+"(?: aria-haspopup="dialog")?>.*{action}</button>')
        for action in ("Добавить", "Удалить"):
            self.assertRegex(page, f'<button id="[^"]+" type="button" class="[^"]+"[^>]* hidden>.*{action}</button>')
        for action in ("delete", "refresh", "discard", "leave", "save"):
            self.assertIn(f'<dialog id="{action}-house-dialog"', page)
        self.assertIn("Несохранённые изменения будут потеряны.", page)
        self.assertEqual(page.count('autofocus>Отмена</button>'), 4)
        self.assertIn('id="save-preview"', page)
        self.assertIn('scope="col">Станет</th>', page)
        self.assertIn('id="units-divider" role="separator"', page)
        self.assertIn('autofocus>Остаться</button>', page)
        for path in ("/facilities/", "/facilities/enterprises?all=1",
                     "/facilities/enterprises/1/general", "/facilities/boiler-houses/1/general",
                     "/facilities/boiler-houses/1/units", "/facilities/boiler-houses/1/equipment",
                     "/facilities/boiler-houses/1/heat-network"):
            remote = self.client.get(path, environ_overrides={"REMOTE_ADDR": "192.0.2.1"})
            self.assertEqual(remote.status_code, 403)

    def test_tree_and_filter(self):
        self.enterprise(1, "Альфа")
        self.enterprise(2, "Бета")
        self.enterprise(3, "Ёлка", selected=False)
        self.enterprise(4, "Гамма", selected=False)
        db.session.add_all([
            BoilerHouse(id=1, enterprise_id=1, name="Северная"),
            BoilerHouse(id=2, enterprise_id=1, name="Восточная"),
            BoilerHouse(id=3, enterprise_id=3, name="Южная"),
        ])
        db.session.commit()
        page = self.client.get("/facilities/").get_data(as_text=True)
        self.assertIn("Ёлка", page)
        self.assertIn("Южная", page)
        self.assertNotIn("Бета", page)
        self.assertNotIn("Гамма", page)
        self.assertIn("Альфа", page)
        self.assertLess(page.index("Восточная"), page.index("Северная"))

        url = "/facilities/enterprises"
        self.assertEqual(self.client.get(url).json["total"], 2)
        self.assertEqual(self.client.get(url, query_string={"q": "Бета"}).json["total"], 0)
        full = self.client.get(url + "?all=1").json
        self.assertEqual(full["total"], 4)
        self.assertIn("Бета", full["html"])
        self.assertIn("Гамма", full["html"])
        self.assertEqual(full["html"].count("Нет связанных котельных"), 2)
        result = self.client.get(url, query_string={"all": 1, "q": "ЕЛКА"}).json
        self.assertEqual(result["total"], 1)
        self.assertIn("Южная", result["html"])
        self.assertNotIn("Северная", result["html"])
        self.assertEqual(self.client.get(url, query_string={"q": "елка"}).json["total"], 1)

    def test_house_search(self):
        self.enterprise(11, "Теплосеть")
        self.enterprise(12, "Завод")
        db.session.add_all([
            BoilerHouse(id=21, enterprise_id=11, name="Котельная № 2"),
            BoilerHouse(id=22, enterprise_id=11, name="Котельная №3"),
            BoilerHouse(id=23, enterprise_id=11, name="Южная"),
            BoilerHouse(id=24, enterprise_id=12, name="Северная"),
        ])
        db.session.commit()
        url = "/facilities/enterprises"
        for show_all in (0, 1):
            result = self.client.get(url, query_string={"q": "КОТЕЛЬНАЯ", "all": show_all}).json
            self.assertEqual(result["total"], 1)
            self.assertIn('data-enterprise="11" open', result["html"])
            self.assertIn("Теплосеть", result["html"])
            self.assertEqual(result["html"].count("data-house="), 2)
            self.assertNotIn("Южная", result["html"])
            self.assertNotIn("Завод", result["html"])
        for query in ("№2", "№ 2", "котельная №2"):
            result = self.client.get(url, query_string={"q": query}).json
            self.assertIn('data-house="21"', result["html"])
            self.assertNotIn('data-house="22"', result["html"])
        parent = self.client.get(url, query_string={"q": "теплосеть"}).json
        self.assertEqual(parent["html"].count("data-house="), 3)

    def test_enterprise_without_houses(self):
        self.enterprise(8, "Завод", selected=False)
        db.session.commit()
        path = "/facilities/enterprises/8/general"
        tree = self.client.get("/facilities/enterprises?all=1").json["html"]
        self.assertIn(f'data-general="{path}"', tree)
        page = self.client.get(path).get_data(as_text=True)
        self.assertIn("Сведения о предприятии", page)
        self.assertIn("<dd>Завод</dd>", page)
        self.assertNotIn("Сведения о котельной", page)
        self.assertNotIn("edit-mode", page)
        creating = self.client.get(path + "?new=1").get_data(as_text=True)
        self.assertIn('<fieldset id="house-fields" aria-labelledby="house-heading">', creating)
        self.assertIn("Новая котельная", creating)
        self.assertEqual(self.client.get("/facilities/enterprises/9/general").status_code, 404)

    def test_tree_labels(self):
        self.enterprise(7, "  ")
        self.enterprise(8, "Центр")
        db.session.add_all([
            BoilerHouse(id=10, enterprise_id=7, name="Котельная"),
            BoilerHouse(id=11, enterprise_id=7, name="Котельная"),
            BoilerHouse(id=12, enterprise_id=8, name="Котельная"),
        ])
        db.session.commit()
        tree = self.client.get("/facilities/enterprises").json["html"]
        self.assertIn("Предприятие · № 7", tree)
        self.assertIn("Котельная · № 10", tree)
        self.assertIn("Котельная · № 11", tree)
        self.assertNotIn("Котельная · № 12", tree)

    def test_general_information(self):
        db.session.add_all([
            Territory(id=51, name="Витебский", number=2, city_code=0, district_code=0,
                      secondary_city_code=0, secondary_district_code=0,
                      is_regionally_subordinate=False, tracks_thermal_energy=True),
            Agency(id=33013, name="Министерство энергетики", short_name="Минэнерго",
                   number=7, use_short_name=True),
            Enterprise(id=1, name="Теплосеть", is_selected=False, territory_id=51,
                       agency_id=33013, address="ул. Лесная, 5"),
            BoilerHouse(id=12, enterprise_id=1, name="Северная", address="ул. Новая, 6",
                        registration_number="А-012", is_mini_chp=True, heat_output=0,
                        electricity_output=12.5, connected_heat_load=5.75, notes="Запись <тест>"),
        ])
        db.session.commit()
        path = "/facilities/boiler-houses/12/general"
        self.assertIn(f'data-general="{path}"', self.client.get("/facilities/").get_data(as_text=True))
        page = self.client.get(path).get_data(as_text=True)
        self.assertIn('aria-controls="house-fields" aria-pressed="false"', page)
        self.assertIn('id="general-hint"', page)
        self.assertIn('<fieldset id="house-fields" aria-labelledby="house-heading" disabled>', page)
        fields = page.split("<fieldset")[1].split("</fieldset>")[0]
        self.assertNotIn('name="version"', fields)
        self.assertNotIn('name="csrf_token"', fields)
        self.assertEqual(fields.count('class="house-value"'), 8)
        for value in ("Теплосеть", "ул. Лесная, 5", "Витебский", "51", "Министерство энергетики",
                      "33013", "Минэнерго"):
            self.assertIn(f"<dd>{value}</dd>", page)
        for name, value in (("name", "Северная"), ("address", "ул. Новая, 6"),
                            ("registration_number", "А-012"), ("heat_output", "0,00"),
                            ("electricity_output", "12,50"), ("connected_heat_load", "5,75")):
            self.assertRegex(page, f'<input name="{name}"[^>]*value="{value}"')
        self.assertIn('name="is_mini_chp" checked', page)
        self.assertNotIn("readonly", page)
        self.assertIn('Запись &lt;тест&gt;</textarea>', page)
        self.assertIn("По ЭЭ, кВт/час", page)
        self.assertIn('action="/facilities/boiler-houses/12/save"', page)
        self.assertIn('data-delete="/facilities/boiler-houses/12/delete"', page)
        self.assertIn('data-new-house="/facilities/enterprises/1/general?new=1"', page)
        self.assertEqual(self.client.post(path).status_code, 405)
        enterprise = self.client.get("/facilities/enterprises/1/general").get_data(as_text=True)
        self.assertIn("Витебский", enterprise)
        self.assertIn("Министерство энергетики", enterprise)
        self.assertIn("Минэнерго", enterprise)
        self.assertIn('data-new-house="/facilities/enterprises/1/general?new=1"', enterprise)
        self.assertNotIn("<input", enterprise)
        self.assertNotIn("Северная", enterprise)

    def test_boiler_units_for_selected_house(self):
        self.enterprise(1, "Теплосеть")
        db.session.add_all([
            BoilerHouse(id=1, enterprise_id=1, name="Северная"),
            BoilerHouse(id=2, enterprise_id=1, name="Южная"),
            BoilerModel(id=1, brand="ДЕ-25", power=25),
            BoilerType(id=1, name="Паровой"),
            BurnerModel(id=1, brand="ГМГ-4", power=4),
            MeasurementUnit(id=1, name="Гкал/час"),
            MeasurementUnit(id=2, name="МВт"),
            BoilerUnit(id=1, boiler_house_id=1, boiler_model_id=1, boiler_type_id=1,
                       inventory_number="002", registration_number="Р-778", commissioning_year=1982,
                       burner_id=1, thermal_power_unit_id=1, rated_thermal_power=Decimal("16.030"),
                       electrical_power_unit_id=2, rated_electrical_power=Decimal("3.869"),
                       primary_thermal_efficiency=Decimal("89.25"), backup_thermal_efficiency=85,
                       primary_electrical_efficiency=40, backup_electrical_efficiency=35),
            BoilerUnit(id=2, boiler_house_id=1, boiler_model_id=1, boiler_type_id=1,
                       rated_thermal_power=10, rated_electrical_power=0, primary_thermal_efficiency=0),
            BoilerUnit(id=3, boiler_house_id=2, boiler_model_id=1, boiler_type_id=1),
        ])
        db.session.commit()
        path = "/facilities/boiler-houses/1/units"
        self.assertIn(f'data-units="{path}"', self.client.get("/facilities/").get_data(as_text=True))
        page = self.client.get(path).get_data(as_text=True)
        self.assertEqual(page.count('scope="col"'), 15)
        self.assertIn('id="new-unit-row"', page)
        self.assertIn('data-delete-unit="/facilities/boiler-houses/1/units/1/delete"', page)
        self.assertEqual(re.findall(r'<th colspan="4" scope="colgroup">(.*?)</th>', page),
                         ["Выработка тепловой энергии", "Выработка электроэнергии"])
        self.assertEqual(page.count(">КПД, %</th>"), 2)
        body = page.split("<tbody>")[1].split("</tbody>")[0]
        self.assertEqual(body.count('class="choice-trigger"'), 10)
        self.assertEqual(re.findall(r'<span>(.*?)</span>', body), [
            "ДЕ-25", "Паровой", "ГМГ-4", "Гкал/час", "МВт", "ДЕ-25", "Паровой", "—", "—", "—",
        ])
        self.assertEqual(re.findall(r'<input name="[^"]+"[^>]*value="([^"]*)"', body), [
            "002", "Р-778", "1982", "16,03", "89,25", "85", "3,869", "40", "35",
            "", "", "", "10", "0", "", "0", "", "",
        ])

    def test_empty_and_missing_house_units(self):
        self.enterprise(1, "Теплосеть")
        db.session.add(BoilerHouse(id=1, enterprise_id=1, name="Северная"))
        db.session.commit()
        page = self.client.get("/facilities/boiler-houses/1/units").get_data(as_text=True)
        self.assertIn("У этой котельной нет котлоагрегатов", page)
        self.assertNotIn("<td>", page.split("</tbody>")[0])
        self.assertEqual(self.client.get("/facilities/boiler-houses/2/units").status_code, 404)

    def test_electricity_readonly_without_mini_chp(self):
        self.enterprise(1, "Теплосеть")
        db.session.add_all([
            BoilerHouse(id=1, enterprise_id=1, name="Первая", is_mini_chp=False, electricity_output=15),
            BoilerHouse(id=2, enterprise_id=1, name="Вторая", is_mini_chp=None),
        ])
        db.session.commit()
        for key, value in ((1, "15,00"), (2, "")):
            page = self.client.get(f"/facilities/boiler-houses/{key}/general").get_data(as_text=True)
            self.assertIn("<label>По ЭЭ", page)
            self.assertIn(f'name="electricity_output" inputmode="decimal" value="{value}" readonly', page)
            self.assertIn('id="electricity-hint"', page)
            self.assertIn("Для ввода отметьте «Мини-ТЭЦ»", page)
            self.assertNotIn("checked", page)
            self.assertIn("<dd>—</dd>", page)
        self.assertEqual(self.client.get("/facilities/boiler-houses/3/general").status_code, 404)

    def form_tokens(self, path):
        page = self.client.get(path).get_data(as_text=True)
        return dict(re.findall(r'name="(csrf_token|version|unit_version)" value="([^"]+)"', page))

    def unit_fixture(self):
        self.enterprise(1, "Теплосеть")
        db.session.add_all([
            BoilerHouse(id=1, enterprise_id=1, name="Северная"),
            BoilerHouse(id=2, enterprise_id=1, name="Южная"),
            BoilerModel(id=1, brand="ДЕ-25", power=25),
            BoilerType(id=1, name="Паровой"),
            BurnerModel(id=1, brand="ГМГ-4", power=4),
            MeasurementUnit(id=1, name="Гкал/час"),
            MeasurementUnit(id=2, name="МВт"),
        ])
        db.session.commit()
        return "/facilities/boiler-houses/1/units/"

    def test_create_edit_delete_unit(self):
        base = self.unit_fixture()
        save = "/facilities/boiler-houses/1/save"
        form = self.client.get(base.rstrip("/")).get_data(as_text=True)
        self.assertNotIn('name="boiler_house_id"', form)
        self.assertEqual(form.count('class="choice-trigger"'), 5)
        for table in ("boiler_models", "boiler_types", "burner_models", "measurement_units"):
            self.assertIn(f'data-options="/admin/{table}/data?mode=options"', form)
            self.assertIn(f'data-url="/admin/{table}/new?related=1"', form)
        token = self.form_tokens("/facilities/boiler-houses/1/general")
        added = self.client.post("/admin/boiler_types/new?related=1", data={**token, "name": "Новый тип"})
        self.assertEqual(added.status_code, 201)
        result = self.client.post(save, data={**token, "unit_changes": json.dumps({
            "boiler_house_id": "2", "boiler_type_id": added.json["code"], "boiler_model_id": "1",
            "burner_id": "1", "inventory_number": "002", "registration_number": "А-20",
            "thermal_power_unit_id": "1", "rated_thermal_power": "16,03", "commissioning_year": "1997",
            "electrical_power_unit_id": "2", "rated_electrical_power": "1.045",
            "primary_thermal_efficiency": "89,75", "backup_thermal_efficiency": "81",
            "primary_electrical_efficiency": "35", "backup_electrical_efficiency": "0",
        })})
        self.assertEqual(result.status_code, 200)
        unit = db.session.execute(sa.select(BoilerUnit)).scalar_one()
        self.assertEqual(unit.boiler_house_id, 1)
        self.assertEqual(unit.boiler_type_id, int(added.json["code"]))
        self.assertEqual(unit.rated_thermal_power, Decimal("16.03"))
        self.assertEqual(unit.rated_electrical_power, Decimal("1.045"))
        self.assertEqual(unit.backup_electrical_efficiency, 0)
        delete = f"{base}{unit.id}/delete"
        page = self.client.get(base.rstrip("/")).get_data(as_text=True)
        for label in ("ДЕ-25", "Новый тип", "ГМГ-4", "Гкал/час", "МВт"):
            self.assertIn(label, page)
        version = re.search(r'data-version="([^"]+)"', page)[1]
        original = self.form_tokens(delete)
        self.assertEqual(original["version"], version)
        changes = json.dumps({
            "id": str(unit.id), "version": version, "boiler_house_id": "2", "burner_id": "",
            "inventory_number": "003", "boiler_type_id": "1", "backup_electrical_efficiency": "12,34",
        })
        other_token = self.form_tokens("/facilities/boiler-houses/2/general")
        wrong = self.client.post("/facilities/boiler-houses/2/save", data={**other_token, "unit_changes": changes})
        self.assertEqual(wrong.status_code, 404)
        update = self.client.post(save, data={**token, "unit_changes": changes})
        self.assertEqual(update.status_code, 200)
        self.assertEqual(unit.boiler_house_id, 1)
        self.assertEqual(unit.boiler_type_id, 1)
        self.assertIsNone(unit.burner_id)
        self.assertEqual(unit.backup_electrical_efficiency, Decimal("12.34"))
        self.assertEqual(unit.inventory_number, "003")
        self.assertEqual(unit.registration_number, "А-20")
        self.assertEqual(self.client.post(save, data={**token, "unit_changes": changes}).status_code, 409)
        self.assertEqual(self.client.post(delete, data=original).status_code, 409)
        wrong_house = delete.replace("houses/1/", "houses/2/")
        self.assertEqual(self.client.get(wrong_house).status_code, 404)
        self.assertEqual(self.client.post(wrong_house, data=self.form_tokens(delete)).status_code, 404)
        self.assertEqual(self.client.post(delete).status_code, 400)
        self.assertIn("003", self.client.get(delete).get_data(as_text=True))
        staged = self.client.post(delete, data=self.form_tokens(delete))
        self.assertEqual(staged.status_code, 200)
        self.assertEqual(self.client.get(delete).status_code, 200)
        result = self.client.post(save, data={**token, "deletion": json.dumps(staged.json["deletion"])})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.client.get(delete).status_code, 404)
        self.assertIsNotNone(db.session.get(BoilerHouse, 1))

    def test_unit_validation_and_permissions(self):
        self.unit_fixture()
        save = "/facilities/boiler-houses/1/save"
        token = self.form_tokens("/facilities/boiler-houses/1/general")
        data = {"boiler_model_id": "1", "boiler_type_id": "1"}
        self.assertEqual(self.client.post(save, data={"unit_changes": json.dumps(data)}).status_code, 400)
        self.assertEqual(self.client.post(save, data=token, environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code, 403)
        self.assertEqual(self.client.post(save, data={**token, "unit_changes": "invalid"}).status_code, 400)
        for field, value in (("boiler_model_id", ""), ("boiler_type_id", ""), ("burner_id", "999"),
                             ("thermal_power_unit_id", "bad"), ("rated_thermal_power", "1.1234"),
                             ("primary_electrical_efficiency", "12,345"), ("commissioning_year", "год")):
            response = self.client.post(save, data={
                **token, "name": "Изменение", "unit_changes": [json.dumps(data), json.dumps({**data, field: value})],
            })
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json["field"], field)
            self.assertEqual(response.json["unit_index"], 1)
        self.assertEqual(db.session.get(BoilerHouse, 1).name, "Северная")
        self.assertIsNone(db.session.scalar(sa.select(BoilerUnit)))

    def detail_fixture(self):
        base = self.unit_fixture()
        db.session.add_all([
            EnergyResourceType(id=1, name="Природный газ", unit="м³", coal_equivalent_factor=1,
                               standard_unit="м³", standard_unit_conversion_factor=1,
                               is_boiler_furnace_fuel=True, is_local=False),
            Organization(id=1, name="Теплосервис"), Reagent(id=1, name="Реагент А"),
            Document(id=1, content=b"test-content"),
        ])
        db.session.commit()
        self.fuel = {"kind": "fuels", "fuel_type_id": "1", "is_primary": "1"}
        self.rni = {"kind": "tests", "organization_id": "1", "conducted_at": "2025-03-01",
                    "test_fuel_consumption": "10,25", "actual_fuel_consumption": "0", "document_id": "1"}
        self.flush = {"kind": "flushes", "organization_id": "1", "flushed_at": "2025-04-04",
                      "reagent_id": "1", "is_boiler_flush": "0"}
        self.new_unit = {"boiler_model_id": "1", "boiler_type_id": "1"}
        self.token = self.form_tokens("/facilities/boiler-houses/1/general")
        return base

    def save_details(self, unit, *details, **fields):
        return self.client.post("/facilities/boiler-houses/1/save", data={
            **self.token, **fields, "unit_changes": json.dumps({**unit, "details": details}),
        })

    def test_unit_details_save_and_display(self):
        base = self.detail_fixture()
        result = self.save_details(self.new_unit, self.fuel, self.rni, self.flush)
        self.assertEqual(result.status_code, 200)
        unit_id, = result.json["saved_unit_ids"]
        for model in (BoilerFuel, BoilerPerformanceTest, BoilerFlush):
            self.assertEqual(db.session.execute(sa.select(model.boiler_unit_id)).scalar_one(), unit_id)
        page = self.client.get(base.rstrip("/")).get_data(as_text=True)
        self.assertEqual(page.count(f'data-owner="{unit_id}"'), 3)
        for text in ("Природный газ", "Теплосервис", "Реагент А", "01.03.2025", "10,25",
                     "04.04.2025", "/admin/documents/1/download"):
            self.assertIn(text, page)
        self.assertNotIn("test-content", page)
        self.assertNotIn("Природный газ", self.client.get("/facilities/boiler-houses/2/units").get_data(as_text=True))

        unit = {"id": str(unit_id), "version": self.form_tokens(f"{base}{unit_id}/delete")["version"]}
        self.assertEqual(self.save_details(unit, self.fuel).status_code, 422)
        duplicate = self.save_details(unit, self.rni, self.flush)
        self.assertEqual(duplicate.status_code, 409)
        self.assertIn("Совпадают котлоагрегат", duplicate.json["comparison"])
        confirmed = self.save_details(unit, self.rni, self.flush,
                                      duplicate_confirmation=duplicate.json["duplicate_confirmation"])
        self.assertEqual(confirmed.status_code, 200)
        self.assertEqual(len(db.session.scalars(sa.select(BoilerFlush)).all()), 2)

    def saved_details(self):
        base = self.detail_fixture()
        rni = {**self.rni, "conducted_at": "2025-03-01T11:24:30"}
        result = self.save_details(self.new_unit, self.fuel, rni, self.flush)
        self.assertEqual(result.status_code, 200)
        page = self.client.get(base.rstrip("/")).get_data(as_text=True)
        details = {}
        for key in ("fuels", "tests", "flushes"):
            path = f"{base}1/{key}/1/delete"
            self.assertIn(f'data-delete-detail="{path}"', page)
            version = self.form_tokens(path)["version"]
            self.assertIn(f'data-version="{version}"', page)
            details[key] = {"id": "1", "version": version, "kind": key}
        unit = {"id": "1", "version": self.form_tokens(base + "1/delete")["version"]}
        return base, unit, details

    def test_edit_all_details_and_reject_stale_changes(self):
        base, unit, rows = self.saved_details()
        delete = base + "1/tests/1/delete"
        previous = self.form_tokens(delete)
        result = self.save_details(
            unit, {**rows["fuels"], "is_primary": "0", "boiler_unit_id": "2"},
            {**rows["tests"], "conducted_at": "2025-03-03", "actual_fuel_consumption": "34,50", "document_id": ""},
            {**rows["flushes"], "is_boiler_flush": "1", "flushed_at": "2025-04-05"},
        )
        self.assertEqual(result.status_code, 200)
        fuel = db.session.execute(sa.select(BoilerFuel)).scalar_one()
        self.assertFalse(fuel.is_primary)
        self.assertEqual(fuel.boiler_unit_id, 1)
        rni = db.session.execute(sa.select(BoilerPerformanceTest)).scalar_one()
        self.assertEqual(rni.conducted_at.isoformat(), "2025-03-03T11:24:30")
        self.assertEqual(rni.actual_fuel_consumption, Decimal("34.50"))
        self.assertEqual(rni.test_fuel_consumption, Decimal("10.25"))
        self.assertIsNone(rni.document_id)
        flush = db.session.execute(sa.select(BoilerFlush)).scalar_one()
        self.assertTrue(flush.is_boiler_flush)
        self.assertEqual(flush.flushed_at.day, 5)
        self.assertEqual(self.client.post(delete, data=previous).status_code, 409)
        for row in rows.values():
            self.assertEqual(self.save_details(unit, row, name="Другая").status_code, 409)
        self.assertEqual(db.session.get(BoilerHouse, 1).name, "Северная")
        self.assertIsNotNone(db.session.get(Document, 1))

    def test_detail_ownership_and_deletion(self):
        base, unit, rows = self.saved_details()
        db.session.add(BoilerUnit(id=2, boiler_house_id=1, boiler_model_id=1, boiler_type_id=1))
        db.session.commit()
        other = {"id": "2", "version": self.form_tokens(base + "2/delete")["version"]}
        self.assertEqual(self.save_details(other, rows["fuels"]).status_code, 404)
        self.assertEqual(self.save_details(unit, rows["tests"], rows["tests"]).status_code, 400)
        for key, model in (("fuels", BoilerFuel), ("tests", BoilerPerformanceTest), ("flushes", BoilerFlush)):
            path = f"{base}1/{key}/1/delete"
            token = self.form_tokens(path)
            self.assertEqual(self.client.post(path).status_code, 400)
            remote = self.client.post(path, data=token, environ_overrides={"REMOTE_ADDR": "192.0.2.1"})
            self.assertEqual(remote.status_code, 403)
            wrong_parent = {**token, "unit_version": other["version"]}
            self.assertEqual(self.client.post(f"{base}2/{key}/1/delete", data=wrong_parent).status_code, 404)
            self.assertEqual(self.client.post(path.replace("houses/1", "houses/2"), data=token).status_code, 404)
            staged = self.client.post(path, data=token)
            self.assertEqual(staged.status_code, 200)
            self.assertIsNotNone(db.session.get(model, 1))
            result = self.client.post("/facilities/boiler-houses/1/save", data={
                **self.token, "deletion": json.dumps(staged.json["deletion"]),
            })
            self.assertEqual(result.status_code, 200)
            self.assertIsNone(db.session.get(model, 1))
            self.assertEqual(self.client.post(path, data=token).status_code, 404)
        self.assertIsNotNone(db.session.get(BoilerUnit, 1))
        self.assertIsNotNone(db.session.get(Document, 1))

    def test_deletion_plan_is_explicit_and_atomic(self):
        base, _, _ = self.saved_details()
        db.session.execute(sa.text("PRAGMA foreign_keys=ON"))
        changes = {**self.token, "deletion": []}
        save = "/facilities/boiler-houses/1/save"
        for kind in ("fuels", "flushes", "tests"):
            path = base + f"1/{kind}/1/delete"
            staged = self.client.post(path, data=self.form_tokens(path))
            changes["deletion"].append(json.dumps(staged.json["deletion"]))
        unit = base + "1/delete"
        staged = self.client.post(unit, data={**self.form_tokens(unit), "deletion": changes["deletion"]})
        self.assertEqual(staged.status_code, 200)
        changes["deletion"].append(json.dumps(staged.json["deletion"]))
        self.assertEqual(self.client.post("/facilities/boiler-houses/1/delete", data=changes).status_code, 200)
        for model in (BoilerHouse, BoilerUnit, BoilerFuel, BoilerFlush, BoilerPerformanceTest):
            self.assertIsNotNone(db.session.get(model, 1))

        # A partial plan must neither cascade nor commit the preceding deletions.
        partial = changes["deletion"][:2] + changes["deletion"][3:]
        blocked = self.client.post(save, data={**changes, "deletion": partial})
        self.assertEqual(blocked.status_code, 409)
        self.assertIn("boiler_performance_tests", blocked.json["references"])
        self.assertIsNotNone(db.session.get(BoilerFuel, 1))
        failed = self.client.post(save, data={**changes, "name": ""})
        self.assertEqual(failed.status_code, 422)
        self.assertIsNotNone(db.session.get(BoilerUnit, 1))
        self.assertIsNotNone(db.session.get(BoilerFlush, 1))
        changes["deletion"].reverse()
        saved = self.client.post(save, data={**changes, "delete_house": "1"})
        self.assertEqual(saved.status_code, 200)
        for model in (BoilerHouse, BoilerUnit, BoilerFuel, BoilerFlush, BoilerPerformanceTest):
            self.assertIsNone(db.session.get(model, 1))
        self.assertIsNotNone(db.session.get(Document, 1))

    def test_staged_deletion_rechecks_version_and_house(self):
        base, _, _ = self.saved_details()
        path = base + "1/flushes/1/delete"
        staged = self.client.post(path, data=self.form_tokens(path))
        deletion = json.dumps(staged.json["deletion"])
        other = self.form_tokens("/facilities/boiler-houses/2/general")
        self.assertEqual(self.client.post("/facilities/boiler-houses/2/save", data={
            **other, "deletion": deletion,
        }).status_code, 404)
        flush = db.session.get(BoilerFlush, 1)
        flush.is_boiler_flush = True
        db.session.commit()
        save = "/facilities/boiler-houses/1/save"
        self.assertEqual(self.client.post(save, data={**self.token, "deletion": deletion}).status_code, 409)
        self.assertIsNotNone(db.session.get(BoilerFlush, 1))
        for invalid in ("oops", "{}", [deletion, deletion]):
            self.assertEqual(self.client.post(save, data={**self.token, "deletion": invalid}).status_code, 400)

    def test_catalog_drafts_share_the_save_transaction(self):
        self.detail_fixture()
        unit = {**self.new_unit, "boiler_type_id": "draft-1"}
        drafts = {"draft-1": json.dumps({"name": "Новый тип"}), "draft-2": json.dumps({"name": "Лишний"})}
        bad = self.save_details(unit, {**self.rni, "conducted_at": "bad"}, **drafts)
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(db.session.query(BoilerType).count(), 1)
        result = self.save_details(unit, {**self.rni, "document_id": "draft-3"}, **drafts, **{
            "draft-3": ["{}", (BytesIO(b"new-document"), "test.pdf")],
        })
        self.assertEqual(result.status_code, 200)
        self.assertEqual(db.session.query(BoilerType).count(), 2)
        self.assertEqual(db.session.get(BoilerType, db.session.get(BoilerUnit, 1).boiler_type_id).name, "Новый тип")
        doc_id = db.session.get(BoilerPerformanceTest, 1).document_id
        document = db.session.get(Document, doc_id)
        self.assertEqual(document.content, b"new-document")
        self.assertEqual((document.filename, document.mime_type), ("test.pdf", "application/pdf"))
        self.assertIn(b"test.pdf", self.client.get("/facilities/boiler-houses/1/units").data)
        response = self.client.get(f"/admin/documents/{doc_id}/download")
        self.assertEqual(response.headers["Content-Disposition"], "attachment; filename=test.pdf")
        self.assertEqual(response.data, b"new-document")

    def test_duplicate_confirmation_does_not_commit_drafts_or_deletions(self):
        base, _, _ = self.saved_details()
        path = base + "1/flushes/1/delete"
        staged = self.client.post(path, data=self.form_tokens(path))
        data = {
            **self.token, "deletion": json.dumps(staged.json["deletion"]),
            "draft-1": json.dumps({"name": "Новый тип"}),
            "unit_changes": [json.dumps({**self.new_unit, "boiler_type_id": "draft-1"})] * 2,
        }
        save = "/facilities/boiler-houses/1/save"
        response = self.client.post(save, data=data)
        self.assertEqual(response.status_code, 409)
        self.assertIsNotNone(db.session.get(BoilerFlush, 1))
        self.assertEqual(db.session.query(BoilerType).count(), 1)
        self.assertEqual(db.session.query(BoilerUnit).count(), 1)
        data["duplicate_confirmation"] = response.json["duplicate_confirmation"]
        self.assertEqual(self.client.post(save, data=data).status_code, 200)
        self.assertIsNone(db.session.get(BoilerFlush, 1))
        self.assertEqual(db.session.query(BoilerType).count(), 2)
        self.assertEqual(db.session.query(BoilerUnit).count(), 3)

    def test_catalog_draft_form_cannot_write_directly(self):
        self.detail_fixture()
        path = "/admin/boiler_types/new?related=1&draft=1"
        self.assertIn("Добавить в черновик", self.client.get(path).get_data(as_text=True))
        self.assertEqual(self.client.post(path, data={**self.token, "name": "Новый тип"}).status_code, 400)
        self.assertIsNone(db.session.scalar(sa.select(BoilerType).where(BoilerType.name == "Новый тип")))

    def test_check_fuel_uniqueness_after_edits(self):
        _, unit, rows = self.saved_details()
        edit = {**rows["fuels"], "is_primary": "0"}
        self.assertEqual(self.save_details(unit, edit, self.fuel).status_code, 200)
        self.assertEqual(self.save_details(unit, self.fuel).status_code, 422)
        self.assertEqual(sorted(db.session.scalars(sa.select(BoilerFuel.is_primary))), [False, True])

    def test_invalid_details_reject_entire_save(self):
        self.detail_fixture()
        for record, field in (
            (self.fuel, "fuel_type_id"), ({**self.rni, "conducted_at": "invalid"}, "conducted_at"),
            ({**self.flush, "reagent_id": "2"}, "reagent_id"), ({**self.rni, "document_id": "2"}, "document_id"),
            ({**self.rni, "test_fuel_consumption": "1,234"}, "test_fuel_consumption"),
        ):
            result = self.save_details(self.new_unit, self.fuel, record, name="Другая")
            self.assertEqual(result.status_code, 422)
            self.assertEqual(result.json["field"], field)
            self.assertEqual(result.json["detail_index"], 1)
            self.assertEqual(result.json["unit_index"], 0)
        self.assertEqual(self.save_details(self.new_unit, {"kind": "unknown"}).status_code, 400)
        self.assertIsNone(db.session.scalar(sa.select(BoilerUnit)))
        self.assertIsNone(db.session.scalar(sa.select(BoilerFuel)))
        self.assertEqual(db.session.get(BoilerHouse, 1).name, "Северная")

    def test_blocked_unit_deletion_lists_all_linked_sections(self):
        base, _, _ = self.saved_details()
        db.session.execute(sa.text("PRAGMA foreign_keys=ON"))
        path = base + "1/delete"
        result = self.client.post(path, data=self.form_tokens(path))
        self.assertEqual(result.status_code, 409)
        links = result.json["references"]
        for table in ("boiler_fuels", "boiler_performance_tests", "boiler_flushes"):
            self.assertIn(f'href="/admin/{table}/1/edit"', links)
        for value in ("Природный газ", "Теплосервис", "Реагент А", "01.03.2025", "04.04.2025"):
            self.assertIn(value, links)
        self.assertNotIn("test-content", links)

    def test_unit_with_linked_fuel_cannot_be_deleted(self):
        base = self.unit_fixture()
        db.session.add_all([
            BoilerUnit(id=1, boiler_house_id=1, boiler_type_id=1, boiler_model_id=1, inventory_number=""),
            BoilerFuel(id=1, boiler_unit_id=1, fuel_type_id=1, is_primary=True),
        ])
        db.session.commit()
        db.session.execute(sa.text("PRAGMA foreign_keys=ON"))
        delete = base + "1/delete"
        result = self.client.post(delete, data=self.form_tokens(delete))
        self.assertEqual(result.status_code, 409)
        self.assertIn("связанные записи", result.json["message"])
        self.assertIn('href="/admin/boiler_fuels/1/edit"', result.json["references"])
        self.assertIsNotNone(db.session.get(BoilerUnit, 1))
        self.assertIsNotNone(db.session.get(BoilerFuel, 1))

    def test_house_changes(self):
        self.enterprise(7, "Завод")
        self.enterprise(8, "Теплосеть")
        db.session.commit()
        create = "/facilities/enterprises/7/boiler-houses"
        token = self.form_tokens("/facilities/enterprises/7/general?new=1")
        self.assertEqual(self.client.post(create, data={"name": "Проверка"}).status_code, 400)
        self.assertEqual(self.client.post(create, data=token, environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code, 403)
        for invalid in ({"name": " "}, {"name": "А", "heat_output": "1,234"}):
            self.assertEqual(self.client.post(create, data={**token, **invalid}).status_code, 422)
        response = self.client.post(create, data={
            **token, "name": "Новая", "enterprise_id": "8", "heat_output": "4,20",
            "is_mini_chp": "1", "electricity_output": "2.3", "registration_number": "А-12",
        })
        self.assertEqual(response.status_code, 201)
        house = db.session.execute(sa.select(BoilerHouse)).scalar_one()
        self.assertEqual(house.enterprise_id, 7)
        self.assertEqual(house.heat_output, Decimal("4.20"))
        self.assertEqual(house.electricity_output, Decimal("2.30"))
        house.meters_heat_for_heating = True
        db.session.commit()
        path = response.json["url"]
        base = path.removesuffix("general")
        self.assertEqual(response.json["units_url"], base + "units")
        original = self.form_tokens(path)
        for action in ("save", "delete"):
            invalid = self.client.post(base + action, data={**original, "csrf_token": "invalid"})
            self.assertEqual(invalid.status_code, 400)
            self.assertIn("обновите страницу", invalid.json["message"])
        update = self.client.post(base + "save", data={
            **original, "name": "Южная", "is_mini_chp": "0", "electricity_output": "9",
            "enterprise_id": "8",
        })
        self.assertEqual(update.status_code, 200)
        self.assertEqual(house.name, "Южная")
        self.assertFalse(house.is_mini_chp)
        self.assertEqual(house.electricity_output, Decimal("2.30"))
        self.assertTrue(house.meters_heat_for_heating)
        self.assertEqual(house.enterprise_id, 7)
        self.assertEqual(house.registration_number, "А-12")
        for action in ("save", "delete"):
            self.assertEqual(self.client.post(base + action, data=original).status_code, 409)
        staged = self.client.post(base + "delete", data=self.form_tokens(path))
        self.assertTrue(staged.json["can_delete"])
        self.assertEqual(self.client.get(path).status_code, 200)
        deleted = self.client.post(base + "save", data={**self.form_tokens(path), "delete_house": "1"})
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(deleted.json["has_houses"])
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertIsNotNone(db.session.get(Enterprise, 7))

    def test_auxiliary_equipment(self):
        self.enterprise(1, "Теплосеть")
        house = BoilerHouse(id=1, enterprise_id=1, name="Северная")
        db.session.add_all([
            house, WaterHeaterModel(id=1, brand="ВН-1", power=5),
            EconomizerModel(id=2, brand="ЭК-2", power=10),
            DeaeratorModel(id=3, brand="ДА-3", power=15),
            FuelOilHeaterModel(id=4, brand="ПМ-4", power=20),
            CombustionControllerModel(id=5, brand="РГ-5", power=25),
            InstallationLocation(id=6, name="Щит управления"),
            WaterTreatmentSystemModel(id=7, brand="СВО-7", power=30),
        ])
        db.session.commit()
        base = "/facilities/boiler-houses/1/"
        token = self.form_tokens(base + "general")
        fields = {
            "water_heater_model_id": "1", "economizer_model_id": "2", "deaerator_model_id": "3",
            "fuel_oil_heater_model_id": "4", "combustion_controller_model_id": "5",
            "installation_location_id": "6", "water_treatment_system_model_id": "7",
            "meters_heat_for_heating": "1", "meters_heat_for_hot_water": "0",
        }
        saved = self.client.post(base + "save", data={**token, **fields})
        self.assertEqual(saved.status_code, 200)
        for key, value in fields.items():
            self.assertEqual(getattr(house, key), int(value))
        page = self.client.get(base + "general").get_data(as_text=True).split('id="auxiliary-blocks"')[1]
        self.assertIn("Котельно-вспомогательное оборудование", page)
        self.assertIn("Прочее оборудование", page)
        self.assertEqual(page.count('class="button edit-mode"'), 2)
        self.assertEqual(page.count('class="choice-trigger"'), 7)
        for label in ("ВН-1", "ЭК-2", "ДА-3", "ПМ-4", "РГ-5", "Щит управления", "СВО-7"):
            self.assertIn(f"<span>{label}</span>", page)
        self.assertIn('<option value="1" selected>Да</option>', page)
        self.assertIn('<option value="0" selected>Нет</option>', page)
        self.assertEqual(self.client.post(base + "save", data={**token, "name": "Устаревшая"}).status_code, 409)
        cleared = self.client.post(base + "save", data={
            **self.form_tokens(base + "general"), **dict.fromkeys(fields, ""), "notes": "Проверка",
        })
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(house.notes, "Проверка")
        for key in fields:
            self.assertIsNone(getattr(house, key))

    def test_auxiliary_draft_and_validation(self):
        self.enterprise(1, "Завод")
        house = BoilerHouse(id=1, enterprise_id=1, name="Южная")
        db.session.add(house)
        db.session.commit()
        base = "/facilities/boiler-houses/1/"
        data = {
            **self.form_tokens(base + "general"), "name": "Западная", "water_heater_model_id": "draft-1",
            "draft-1": json.dumps({"brand": "ВН-2", "power": "10"}),
        }
        for key, invalid in (("installation_location_id", "999"), ("meters_heat_for_hot_water", "2")):
            response = self.client.post(base + "save", data={**data, key: invalid})
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json["field"], key)
            self.assertEqual(house.name, "Южная")
            self.assertIsNone(db.session.scalar(sa.select(WaterHeaterModel)))
        self.assertEqual(self.client.post(base + "save", data=data).status_code, 200)
        self.assertEqual(db.session.get(WaterHeaterModel, house.water_heater_model_id).brand, "ВН-2")

    def equipment_fixture(self):
        self.unit_fixture()
        db.session.add_all([
            PumpModel(id=1, brand="К 80-50", power=10), PumpType(id=1, name="Сетевой"),
            MeterType(id=1, name="Теплосчётчик"), MeterModel(id=1, brand="ТЭМ-104", meter_type_id=1),
        ])
        db.session.commit()
        base = "/facilities/boiler-houses/1/"
        return base, self.form_tokens(base + "general")

    def test_equipment_create_display_edit(self):
        base, token = self.equipment_fixture()
        page = self.client.get("/facilities/").get_data(as_text=True)
        self.assertIn(f'data-equipment="{base}equipment"', page)
        self.assertIn('scope="colgroup" colspan="4">Насос</th>', page)
        self.assertIn('scope="colgroup" colspan="2">Привод</th>', page)
        self.assertEqual(self.client.get("/facilities/boiler-houses/3/equipment").status_code, 404)
        pump = dict(kind="pumps", boiler_house_id="2", pump_model_id="1", pump_type_id="1",
                    pump_count="10", installed_power="12,345", drive_count="0", has_drive="0")
        meter = dict(kind="meters", meter_model_id="1", verified_at="2025-01-02T10:15", quantity="20")
        result = self.client.post(base + "save", data={
            **token, "equipment_changes": [json.dumps(pump), json.dumps(meter)],
        })
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["equipment_url"], base + "equipment")
        html = self.client.get(base + "equipment").get_data(as_text=True)
        for value in ("К 80-50", "Сетевой", "12,345", 'value="10"', 'value="0" selected',
                      "ТЭМ-104", 'value="2025-01-02"', 'value="20"'):
            self.assertIn(value, html)
        other = self.client.get("/facilities/boiler-houses/2/equipment").get_data(as_text=True)
        self.assertNotIn("data-detail=", other)
        versions = dict(re.findall(r'data-kind="(\w+)" data-detail="1"\s+data-version="([^"]+)"', html))
        update = [
            dict(kind="pumps", id="1", version=versions["pumps"], has_drive="", pump_count="11"),
            dict(kind="meters", id="1", version=versions["meters"], verified_at="2026-03-04"),
        ]
        result = self.client.post(base + "save", data={**token, "equipment_changes": list(map(json.dumps, update))})
        self.assertEqual(result.status_code, 200)
        record = db.session.get(Pump, 1)
        self.assertEqual(record.pump_count, 11)
        self.assertEqual(record.installed_power, Decimal("12.345"))
        self.assertIsNone(record.has_drive)
        self.assertEqual(db.session.get(Meter, 1).verified_at.isoformat(), "2026-03-04T10:15:00")
        version = self.form_tokens(base + "equipment/meters/1/delete")["version"]
        result = self.client.post(base + "save", data={**token, "equipment_changes": json.dumps({
            "kind": "meters", "id": "1", "version": version, "verified_at": "",
        })})
        self.assertEqual(result.status_code, 200)
        self.assertIsNone(db.session.get(Meter, 1).verified_at)

    def test_equipment_validation_and_catalog_rollback(self):
        base, token = self.equipment_fixture()
        data = {
            **token, "name": "Изменение", "draft-1": json.dumps(dict(brand="Новый", power="10")),
            "equipment_changes": [
                json.dumps(dict(kind="pumps", pump_model_id="draft-1", pump_type_id="1")),
                json.dumps(dict(kind="meters", meter_model_id="1", quantity="1,2")),
            ],
        }
        result = self.client.post(base + "save", data=data)
        self.assertEqual(result.status_code, 422)
        self.assertEqual(result.json["equipment_index"], 1)
        self.assertEqual(result.json["field"], "quantity")
        self.assertEqual(db.session.get(BoilerHouse, 1).name, "Северная")
        self.assertIsNone(db.session.get(PumpModel, 2))
        self.assertIsNone(db.session.get(Pump, 1))
        data["equipment_changes"].pop()
        self.assertEqual(self.client.post(base + "save", data=data).status_code, 200)
        self.assertEqual(db.session.get(Pump, 1).pump_model_id, 2)
        self.assertEqual(db.session.get(PumpModel, 2).brand, "Новый")

    def test_equipment_duplicate_confirmation_and_section_scope(self):
        base, token = self.equipment_fixture()
        meter = json.dumps(dict(kind="meters", meter_model_id="1", quantity="1"))
        data = {**token, "equipment_changes": [meter, meter]}
        result = self.client.post(base + "save", data=data)
        self.assertEqual(result.status_code, 409)
        self.assertIn("ТЭМ-104", result.json["comparison"])
        self.assertIsNone(db.session.get(Meter, 1))
        data["duplicate_confirmation"] = result.json["duplicate_confirmation"]
        self.assertEqual(self.client.post(base + "save", data=data).status_code, 200)
        self.assertEqual(db.session.get(Meter, 2).quantity, 1)
        invalid = {**token, "equipment_changes": json.dumps(dict(kind="fuels"))}
        self.assertEqual(self.client.post(base + "save", data=invalid).status_code, 400)
        self.assertEqual(self.client.get(base + "equipment/fuels/1/delete").status_code, 404)
        self.assertEqual(self.client.get(base + "units/1/meters/1/delete").status_code, 404)

    def test_equipment_deletion_rechecks_version_and_house(self):
        base, token = self.equipment_fixture()
        db.session.add_all([
            Pump(id=1, boiler_house_id=1, pump_model_id=1, pump_type_id=1),
            Meter(id=1, boiler_house_id=1, meter_model_id=1, quantity=3),
        ])
        db.session.commit()
        plan = []
        for key in ("pumps", "meters"):
            path = base + f"equipment/{key}/1/delete"
            self.assertEqual(self.client.post(path).status_code, 400)
            result = self.client.post(path, data=self.form_tokens(path))
            self.assertEqual(result.status_code, 200)
            plan.append(json.dumps(result.json["deletion"]))
        self.assertIsNotNone(db.session.get(Pump, 1))
        self.assertIsNotNone(db.session.get(Meter, 1))
        data = {**token, "deletion": plan}
        self.assertTrue(self.client.post(base + "delete", data=data).json["can_delete"])
        other = "/facilities/boiler-houses/2/"
        wrong = {**self.form_tokens(other + "general"), "deletion": plan}
        self.assertEqual(self.client.post(other + "save", data=wrong).status_code, 404)
        db.session.get(Meter, 1).quantity = 4
        db.session.commit()
        self.assertEqual(self.client.post(base + "save", data=data).status_code, 409)
        self.assertIsNotNone(db.session.get(Pump, 1))
        path = base + "equipment/meters/1/delete"
        plan[1] = json.dumps(self.client.post(path, data=self.form_tokens(path)).json["deletion"])
        self.assertEqual(self.client.post(base + "save", data=data).status_code, 200)
        self.assertIsNone(db.session.get(Pump, 1))
        self.assertIsNone(db.session.get(Meter, 1))
        self.assertIsNotNone(db.session.get(BoilerHouse, 1))

    def test_heat_network_create_display_edit(self):
        base, token = self.equipment_fixture()
        db.session.add(InstallationType(id=1, name="Подземная"))
        db.session.commit()
        page = self.client.get("/facilities/").get_data(as_text=True)
        self.assertIn(f'data-heat-network="{base}heat-network"', page)
        self.assertIn('data-add-detail="heat_network_segments"', page)
        self.assertIn('scope="colgroup" colspan="5" data-full-width>Участок теплотрассы</th>', page)
        self.assertIn('<th scope="col">Длина, м</th>', page)
        self.assertIn('<th scope="col">Диаметр трубы, мм</th>', page)
        self.assertIn('name="number" aria-label="Номер" maxlength="300"', page)
        self.assertEqual(self.client.get("/facilities/boiler-houses/3/heat-network").status_code, 404)
        segment = dict(kind="heat_network_segments", boiler_house_id="2", number="ТК-0010",
                       length="120,5", pipe_diameter="100", installation_type_id="1", insulation_type_id="draft-1")
        result = self.client.post(base + "save", data={
            **token, "draft-1": json.dumps(dict(name="Минеральная вата")),
            "equipment_changes": [json.dumps(dict(kind="meters", meter_model_id="1", quantity="1")),
                                  json.dumps(segment)],
        })
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["heat_network_url"], base + "heat-network")
        html = self.client.get(base + "heat-network").get_data(as_text=True)
        for value in ('value="ТК-0010"', 'value="120,5"', 'value="100"', "Подземная", "Минеральная вата"):
            self.assertIn(value, html)
        self.assertNotIn("ТЭМ-104", html)
        self.assertNotIn("ТК-0010", self.client.get(base + "equipment").get_data(as_text=True))
        other = self.client.get("/facilities/boiler-houses/2/heat-network").get_data(as_text=True)
        self.assertNotIn("data-detail=", other)
        version = re.search(r'data-version="([^"]+)"', html)[1]
        update = dict(kind=segment["kind"], id="1", version=version, length="0", insulation_type_id="")
        data = {**token, "equipment_changes": json.dumps(update)}
        self.assertEqual(self.client.post(base + "save", data=data).status_code, 200)
        row = db.session.get(HeatNetworkSegment, 1)
        self.assertEqual((row.number, row.length, row.pipe_diameter), ("ТК-0010", Decimal("0"), Decimal("100")))
        self.assertIsNone(row.insulation_type_id)
        self.assertEqual(self.client.post(base + "save", data=data).status_code, 409)

    def test_heat_network_validation_and_duplicates(self):
        base, token = self.equipment_fixture()
        segment = dict(kind="heat_network_segments", number="0010", insulation_type_id="draft-1")
        data = {**token, "draft-1": json.dumps(dict(name="ППУ"))}
        for invalid, field in [({}, "number"), (dict(number="1" * 301), "number"),
                               (dict(length="5,01"), "length"), (dict(pipe_diameter="abc"), "pipe_diameter"),
                               (dict(installation_type_id="4"), "installation_type_id")]:
            data["equipment_changes"] = [json.dumps(segment), json.dumps(dict(kind=segment["kind"], **invalid))]
            result = self.client.post(base + "save", data=data)
            self.assertEqual(result.status_code, 422)
            self.assertEqual((result.json["equipment_index"], result.json["field"]), (1, field))
            self.assertIsNone(db.session.get(InsulationType, 1))
        data["equipment_changes"] = [json.dumps(segment)] * 2
        result = self.client.post(base + "save", data=data)
        self.assertEqual(result.status_code, 409)
        self.assertIn("ППУ", result.json["comparison"])
        self.assertIsNone(db.session.get(HeatNetworkSegment, 1))
        data["duplicate_confirmation"] = result.json["duplicate_confirmation"]
        self.assertEqual(self.client.post(base + "save", data=data).status_code, 200)
        self.assertEqual(db.session.get(HeatNetworkSegment, 2).number, "0010")

    def test_heat_network_staged_deletion(self):
        base, token = self.equipment_fixture()
        db.session.add(HeatNetworkSegment(id=3, boiler_house_id=1, number="А-10", length=0))
        db.session.commit()
        path = base + "equipment/heat_network_segments/3/delete"
        self.assertIn("А-10", self.client.get(path).get_data(as_text=True))
        blocked = self.client.post(base + "delete", data=token)
        self.assertIn('data-reference="heat_network_segments"', blocked.json["references"])
        plan = self.client.post(path, data=self.form_tokens(path)).json["deletion"]
        data = {**token, "deletion": json.dumps(plan)}
        self.assertTrue(self.client.post(base + "delete", data=data).json["can_delete"])
        other = "/facilities/boiler-houses/2/"
        wrong = {**data, **self.form_tokens(other + "general")}
        self.assertEqual(self.client.post(other + "save", data=wrong).status_code, 404)
        db.session.get(HeatNetworkSegment, 3).length = 1
        db.session.commit()
        self.assertEqual(self.client.post(base + "save", data=data).status_code, 409)
        data["deletion"] = json.dumps(self.client.post(path, data=self.form_tokens(path)).json["deletion"])
        self.assertEqual(self.client.post(base + "save", data=data).status_code, 200)
        self.assertIsNone(db.session.get(HeatNetworkSegment, 3))

    def test_house_cannot_delete_with_pump(self):
        self.enterprise(7, "Завод")
        db.session.add_all([
            BoilerHouse(id=12, enterprise_id=7, name="Северная"),
            PumpModel(id=1, brand="Модель", power=1), PumpType(id=1, name="Тип"),
            Pump(id=1, boiler_house_id=12, pump_model_id=1, pump_type_id=1),
        ])
        db.session.commit()
        db.session.execute(sa.text("PRAGMA foreign_keys=ON"))
        base = "/facilities/boiler-houses/12/"
        response = self.client.post(base + "delete", data=self.form_tokens(base + "general"))
        self.assertEqual(response.status_code, 409)
        self.assertIn("связанные записи", response.json["message"])
        self.assertIn('href="/admin/pumps/1/edit"', response.json["references"])
        self.assertIn("Модель · Тип", response.json["references"])
        self.assertIsNotNone(db.session.get(BoilerHouse, 12))
        self.assertIsNotNone(db.session.get(Pump, 1))

    def test_enterprise_sort(self):
        for key, name in enumerate(("Янтарь", "Ёлка", "  альфа ", "Завод", " "), 1):
            self.enterprise(key, name)
            db.session.add(BoilerHouse(id=key, enterprise_id=key, name="Котельная"))
        self.enterprise(6, "Бета")
        db.session.commit()

        def ids(html):
            return [int(key) for key in re.findall(r'data-enterprise="(\d+)"', html)]

        url = "/facilities/enterprises"
        page = self.client.get("/facilities/").get_data(as_text=True)
        self.assertIn('id="sort-enterprises"', page)
        self.assertEqual(ids(page), [1, 2, 3, 4, 5])
        self.assertEqual(ids(self.client.get(url).json["html"]), [1, 2, 3, 4, 5])
        self.assertEqual(ids(self.client.get(url + "?sort=asc").json["html"]), [3, 2, 4, 1, 5])
        self.assertEqual(ids(self.client.get(url + "?sort=desc").json["html"]), [1, 4, 2, 3, 5])
        self.assertEqual(ids(self.client.get(url + "?sort=asc&all=1").json["html"]), [3, 6, 2, 4, 1, 5])
        filtered = self.client.get(url, query_string={"sort": "desc", "q": "Котельная"})
        self.assertEqual(ids(filtered.json["html"]), [1, 4, 2, 3, 5])
        self.assertEqual(self.client.get(url + "?sort=invalid").status_code, 400)

    def test_pagination_with_equal_names(self):
        self.enterprise(0, "Без котельной")
        for key in range(1, PAGE_SIZE + 2):
            self.enterprise(key, "Предприятие")
            db.session.add(BoilerHouse(id=key, enterprise_id=key, name="Котельная"))
        db.session.commit()
        url = "/facilities/enterprises"
        first = self.client.get(url).json
        self.assertEqual(first["total"], PAGE_SIZE + 1)
        self.assertEqual(first["html"].count("data-enterprise="), PAGE_SIZE)
        last = self.client.get(url, query_string={"offset": PAGE_SIZE}).json
        self.assertEqual(last["html"].count("data-enterprise="), 1)
        self.assertIn(f'data-enterprise="{PAGE_SIZE + 1}"', last["html"])
        self.assertIn(f'Предприятие · № {PAGE_SIZE + 1}', last["html"])
        self.enterprise(PAGE_SIZE + 2, "Альфа")
        db.session.commit()
        for sort, last_id in (("asc", PAGE_SIZE + 1), ("desc", PAGE_SIZE + 2)):
            params = {"sort": sort, "offset": PAGE_SIZE + 1, "all": 1}
            last = self.client.get(url, query_string=params).json
            self.assertIn(f'data-enterprise="{last_id}"', last["html"])
        self.assertEqual(self.client.get(url + "?offset=-1").status_code, 400)
