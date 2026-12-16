import unittest

from app import create_app, db
from app.models import Agency, BoilerHouse, Enterprise, Territory
from app.routes.facilities import PAGE_SIZE


class TestConfig:
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"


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
        for path in ("/facilities/", "/facilities/enterprises?all=1",
                     "/facilities/enterprises/1/general", "/facilities/boiler-houses/1/general"):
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
        self.assertIn('Запись &lt;тест&gt;</textarea>', page)
        self.assertIn("По ЭЭ, кВт/час", page)
        for action in ("Добавить", "Удалить", "Обновить", "Сохранить"):
            self.assertRegex(page, f'<button type="button"[^>]* disabled>.*{action}</button>')
        self.assertNotIn("<form", page)
        self.assertEqual(self.client.post(path).status_code, 405)
        enterprise = self.client.get("/facilities/enterprises/1/general").get_data(as_text=True)
        self.assertIn("Витебский", enterprise)
        self.assertIn("Министерство энергетики", enterprise)
        self.assertIn("Минэнерго", enterprise)
        self.assertIn("Добавить котельную", enterprise)
        self.assertNotIn("<input", enterprise)
        self.assertNotIn("Северная", enterprise)

    def test_general_without_electricity(self):
        self.enterprise(1, "Теплосеть")
        db.session.add_all([
            BoilerHouse(id=1, enterprise_id=1, name="Первая", is_mini_chp=False, electricity_output=15),
            BoilerHouse(id=2, enterprise_id=1, name="Вторая", is_mini_chp=None),
        ])
        db.session.commit()
        for key in (1, 2):
            page = self.client.get(f"/facilities/boiler-houses/{key}/general").get_data(as_text=True)
            self.assertIn("<label hidden>По ЭЭ", page)
            self.assertIn('name="electricity_output" inputmode="decimal" value="" disabled', page)
            self.assertNotIn("15,00", page)
            self.assertNotIn("checked", page)
            self.assertIn("<dd>—</dd>", page)
        self.assertEqual(self.client.get("/facilities/boiler-houses/3/general").status_code, 404)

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
        self.assertEqual(self.client.get(url + "?offset=-1").status_code, 400)
