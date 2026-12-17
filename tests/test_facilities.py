import re
import unittest
from decimal import Decimal

import sqlalchemy as sa

from app import create_app, db
from app.models import (
    Agency, BoilerHouse, BoilerModel, BoilerType, BoilerUnit, BurnerModel, Enterprise,
    MeasurementUnit, Pump, PumpModel, PumpType, Territory,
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
        self.assertEqual(page.count('role="tab"'), 4)
        self.assertEqual(page.count('role="tabpanel"'), 4)
        for action in ("Обновить", "Сохранить"):
            self.assertRegex(page, f'<button id="[^"]+" type="button" class="[^"]+"(?: aria-haspopup="dialog")?>.*{action}</button>')
        for action in ("Добавить", "Удалить"):
            self.assertRegex(page, f'<button id="[^"]+" type="button" class="[^"]+"[^>]* hidden>.*{action}</button>')
        for action in ("delete", "refresh", "discard", "leave"):
            self.assertIn(f'<dialog id="{action}-house-dialog"', page)
        self.assertIn("Несохранённые изменения будут потеряны.", page)
        self.assertEqual(page.count('autofocus>Отмена</button>'), 3)
        self.assertIn('autofocus>Остаться</button>', page)
        for path in ("/facilities/", "/facilities/enterprises?all=1",
                     "/facilities/enterprises/1/general", "/facilities/boiler-houses/1/general",
                     "/facilities/boiler-houses/1/units"):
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
        self.assertEqual(page.count('scope="col"'), 14)
        self.assertEqual(re.findall(r'<th colspan="4" scope="colgroup">(.*?)</th>', page),
                         ["Выработка тепловой энергии", "Выработка электроэнергии"])
        self.assertEqual(page.count(">КПД, %</th>"), 2)
        self.assertEqual(re.findall(r"<td>(.*?)</td>", page), [
            "ДЕ-25", "Паровой", "002", "Р-778", "1982", "ГМГ-4",
            "Гкал/час", "16,03", "89,25", "85", "МВт", "3,869", "40", "35",
            "ДЕ-25", "Паровой", "—", "—", "—", "—", "—", "10", "0", "—", "—", "0", "—", "—",
        ])

    def test_empty_and_missing_house_units(self):
        self.enterprise(1, "Теплосеть")
        db.session.add(BoilerHouse(id=1, enterprise_id=1, name="Северная"))
        db.session.commit()
        page = self.client.get("/facilities/boiler-houses/1/units").get_data(as_text=True)
        self.assertIn("У этой котельной нет котлоагрегатов", page)
        self.assertNotIn("<td>", page)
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
        return dict(re.findall(r'name="(csrf_token|version)" value="([^"]+)"', page))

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
            "enterprise_id": "8", "meters_heat_for_heating": "0",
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
        deleted = self.client.post(base + "delete", data=self.form_tokens(path))
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(deleted.json["has_houses"])
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertIsNotNone(db.session.get(Enterprise, 7))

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
