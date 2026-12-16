import unittest

from app import create_app, db
from app.models import BoilerHouse, Enterprise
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
        for path in ("/facilities/", "/facilities/enterprises?all=1"):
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
