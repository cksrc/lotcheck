"""Stock upload from the made-up Excel file and its answer sheet."""
import base64, json, os, sys, tempfile, threading, time, unittest, urllib.request
from http.server import ThreadingHTTPServer
from io import BytesIO

import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
import data
import login

with open(os.path.join(os.path.dirname(__file__), "fixtures", "stock-answers.json"), encoding="utf-8") as f:
    ANSWERS = json.load(f)


def workbook_bytes(rows, headers=None):
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.append(headers or ANSWERS["headers"])
    for row in rows:
        sheet.append(row)
    buf = BytesIO()
    book.save(buf)
    return buf.getvalue()


class StockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.token_path = os.path.join(cls.tmp.name, "token.json")
        login.TOKEN_FILE = cls.token_path
        data.STOCK_FILE = os.path.join(cls.tmp.name, "stock.json")
        data.FAVOURITES = os.path.join(cls.tmp.name, "favourites.json")
        data.BASKET = os.path.join(cls.tmp.name, "basket.json")
        app.Handler.log_message = lambda *args: None
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tmp.cleanup()

    def setUp(self):
        if os.path.isfile(data.STOCK_FILE):
            os.remove(data.STOCK_FILE)
        with open(self.token_path, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=20) as r:
            return json.loads(r.read().decode())

    def post_file(self, name, content):
        body = {"file_name": name, "content_b64": base64.b64encode(content).decode()}
        raw = json.dumps(body).encode()
        req = urllib.request.Request(self.base + "/api/stock", data=raw, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())

    def test_made_up_file_matches_the_answer_sheet(self):
        out = self.post_file(ANSWERS["file_name"], workbook_bytes(ANSWERS["rows"]))
        self.assertTrue(out["ok"])
        self.assertFalse(out["sample"])
        for key, value in ANSWERS["expect"].items():
            self.assertEqual(out[key], value, key)
        again = self.get("/api/stock")
        self.assertEqual(again["in_stock"], ANSWERS["expect"]["in_stock"])
        self.assertEqual(again["avg_days"], ANSWERS["expect"]["avg_days"])

    def test_missing_column_keeps_the_old_file(self):
        first = self.post_file(ANSWERS["file_name"], workbook_bytes(ANSWERS["rows"]))
        self.assertTrue(first["ok"])
        headers = list(ANSWERS["headers"])
        headers.remove(ANSWERS["headers"][9])
        rows = [row[:9] for row in ANSWERS["rows"]]
        bad = self.post_file("missing.xlsx", workbook_bytes(rows, headers))
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["errors"][0]["key"], "stock_missing")
        self.assertEqual(bad["errors"][0]["name"], ANSWERS["headers"][9])
        kept = self.get("/api/stock")
        self.assertEqual(kept["file_name"], ANSWERS["file_name"])
        self.assertEqual(kept["in_stock"], ANSWERS["expect"]["in_stock"])

    def test_bad_date_is_reported_and_the_rest_loads(self):
        rows = list(ANSWERS["rows"]) + [ANSWERS["bad_date_row"]]
        out = self.post_file("bad-date.xlsx", workbook_bytes(rows))
        self.assertTrue(out["ok"])
        self.assertEqual(out["file_count"], ANSWERS["expect"]["file_count"])
        self.assertEqual(out["errors"][0]["key"], "stock_bad_date")
        self.assertEqual(out["errors"][0]["row"], 9)

    def test_second_upload_replaces_the_numbers(self):
        self.post_file(ANSWERS["file_name"], workbook_bytes(ANSWERS["rows"]))
        only = [ANSWERS["rows"][1]]
        out = self.post_file("one.xlsx", workbook_bytes(only))
        self.assertEqual(out["file_name"], "one.xlsx")
        self.assertEqual(out["file_count"], 1)
        self.assertEqual(out["in_stock"], 1)
        self.assertEqual(out["sold"], 0)
        self.assertEqual(out["on_the_way"], 0)

    def test_numbers_survive_a_restart(self):
        self.post_file(ANSWERS["file_name"], workbook_bytes(ANSWERS["rows"]))
        saved = data.stock()
        self.assertEqual(saved["avg_days"], ANSWERS["expect"]["avg_days"])
        again = data.stock()
        self.assertEqual(again["fastest_model"], ANSWERS["expect"]["fastest_model"])
        self.assertEqual(again["running_out_left"], ANSWERS["expect"]["running_out_left"])
