"""Quick score parts from G3, read from settings numbers."""
import json, os, sys, tempfile, threading, time, unittest, urllib.request
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
import banzai
import data
import login
import pages
import search

ANSWERS = json.load(open(os.path.join(pages.RECORDED, "search-answers.json"), encoding="utf-8"))
SHEET = json.load(open(os.path.join(pages.RECORDED, "ranking-answers.json"), encoding="utf-8"))
INDEX = json.load(open(os.path.join(pages.RECORDED, "search-index.json"), encoding="utf-8"))
with open(os.path.join(os.path.dirname(__file__), "fixtures", "stock-answers.json"), encoding="utf-8") as f:
    STOCK = json.load(f)


def saved_download(url, token=None):
    name = INDEX.get(url)
    if name:
        return pages.load(name)
    raise AssertionError("no saved page for this address")


class ScoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.token_path = os.path.join(cls.tmp.name, "token.json")
        login.TOKEN_FILE = cls.token_path
        data.FAVOURITES = os.path.join(cls.tmp.name, "favourites.json")
        data.BASKET = os.path.join(cls.tmp.name, "basket.json")
        data.REPORTS = os.path.join(cls.tmp.name, "reports")
        data.STOCK_FILE = os.path.join(cls.tmp.name, "stock.json")
        data.SETTINGS_FILE = os.path.join(cls.tmp.name, "settings.json")
        cls.real_download = banzai.download
        banzai.download = saved_download
        search.PAUSE = 0
        app.Handler.log_message = lambda *args: None
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        banzai.download = cls.real_download
        cls.tmp.cleanup()

    def setUp(self):
        search._pages.clear()
        search._session.update(cars=[], found=None, incomplete=False, urls=[], form=None, searches=[])
        if os.path.isfile(data.STOCK_FILE):
            os.remove(data.STOCK_FILE)
        if os.path.isfile(data.SETTINGS_FILE):
            os.remove(data.SETTINGS_FILE)
        with open(self.token_path, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)

    def post(self, path, body):
        raw = json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=raw, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=20) as r:
            return json.loads(r.read().decode())

    def test_no_stock_marks_need_and_speed_unknown(self):
        self.post("/api/find", {"urls": [ANSWERS["small"]["url"]]})
        car = self.get("/api/ranking")["cars"][0]
        self.assertEqual(car["id"], SHEET["small"]["cars"][0]["id"])
        self.assertAlmostEqual(car["need"], 0.5)
        self.assertAlmostEqual(car["speed"], 0.5)
        self.assertTrue(car["need_unknown"])
        self.assertTrue(car["speed_unknown"])
        self.assertAlmostEqual(car["grade_part"], 0.5)
        self.assertTrue(car["grade_unknown"])
        age = __import__("datetime").date.today().year - 2018
        age_part = (10 - age) / (10 - 1)
        self.assertAlmostEqual(car["cond"], age_part / 2, places=5)
        expected = round(100 * (0.3 * 0.5 + 0.3 * 0.5 + 0.2 * 0.5 + 0.2 * car["cond"]))
        self.assertEqual(car["score"], expected)
        self.assertIsNone(car["yen"])
        self.assertIsNone(car["eur"])

    def test_stock_file_sets_need_and_speed_for_a_sold_model(self):
        import base64
        from test_stock import workbook_bytes
        content = workbook_bytes(STOCK["rows"])
        self.post("/api/stock", {"file_name": STOCK["file_name"], "content_b64": base64.b64encode(content).decode()})
        self.post("/api/find", {"urls": [ANSWERS["small"]["url"]]})
        car = self.get("/api/ranking")["cars"][0]
        self.assertAlmostEqual(car["need"], 1.0)
        self.assertAlmostEqual(car["speed"], 1.0)
        self.assertFalse(car["need_unknown"])
        self.assertFalse(car["speed_unknown"])

    def test_settings_numbers_change_the_mileage_part(self):
        with open(data.SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"numbers": {"km_worst": 200000}}, f)
        self.post("/api/find", {"urls": [ANSWERS["small"]["url"]]})
        car = self.get("/api/ranking")["cars"][0]
        km_part = (200000 - 151000) / (200000 - 20000)
        age = __import__("datetime").date.today().year - 2018
        age_part = (10 - age) / (10 - 1)
        self.assertAlmostEqual(car["cond"], (km_part + age_part) / 2, places=5)
