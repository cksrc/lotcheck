"""Basket, two buttons, and the Bids page on sample data."""
import json, os, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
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

SHEET = json.load(open(os.path.join(pages.RECORDED, "ranking-answers.json"), encoding="utf-8"))
INDEX = json.load(open(os.path.join(pages.RECORDED, "search-index.json"), encoding="utf-8"))
LABELS = json.load(open(os.path.join(ROOT, "web", "labels.json"), encoding="utf-8"))


def saved_download(url, token=None):
    name = INDEX.get(url)
    if name:
        return pages.load(name)
    if url.endswith("/car/JP/01a2b0f6-9e56-774d-bc9f-18e8485e5d13"):
        return pages.load("car.html")
    raise AssertionError("no saved page for this address")


class BasketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.token_path = os.path.join(cls.tmp.name, "token.json")
        login.TOKEN_FILE = cls.token_path
        data.FAVOURITES = os.path.join(cls.tmp.name, "favourites.json")
        data.BASKET = os.path.join(cls.tmp.name, "basket.json")
        data.REPORTS = os.path.join(cls.tmp.name, "reports")
        cls.real_download = banzai.download
        cls.real_image = banzai.download_image
        banzai.download = saved_download
        banzai.download_image = lambda url, token=None: (b"\xff\xd8\xff", "image/jpeg")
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
        banzai.download_image = cls.real_image
        cls.tmp.cleanup()

    def setUp(self):
        search._pages.clear()
        search._session.update(cars=[], found=None, incomplete=False, urls=[], form=None, searches=[])
        data._report_jobs.clear()
        data._report_cars.clear()
        data.clear_saved_reports()
        if os.path.isfile(data.BASKET):
            os.remove(data.BASKET)
        if os.path.isfile(data.FAVOURITES):
            os.remove(data.FAVOURITES)
        with open(self.token_path, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=20) as r:
            return json.loads(r.read().decode())

    def post(self, path, body):
        raw = json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=raw, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())

    def find(self, name):
        with open(os.path.join(pages.RECORDED, "search-answers.json"), encoding="utf-8") as f:
            answers = json.load(f)
        self.post("/api/find", {"url": answers[name]["url"]})

    def test_basket_survives_a_new_search_and_keeps_two_buttons(self):
        self.find("many")
        first = self.get("/api/ranking")["cars"][0]["id"]
        added = self.post("/api/basket", {"id": first})
        self.assertTrue(added["ok"])
        self.assertEqual(added["ids"], [first])
        self.find("small")
        kept = self.get("/api/basket")
        self.assertEqual(kept["ids"], [first])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/ranking", wait_until="domcontentloaded")
            page.wait_for_selector("#bid-rows tr", timeout=15000)
            self.assertEqual(page.locator("[data-heart]").count(), 1)
            self.assertEqual(page.locator("[data-basket]").count(), 1)
            self.assertEqual(page.locator("input[type=checkbox]").count(), 0)
            header = page.locator("header.app").inner_text()
            self.assertIn("Bids", header)
            page.goto(self.base + "/bids", wait_until="domcontentloaded")
            page.wait_for_selector(".basket-card", timeout=15000)
            text = page.locator("#page").inner_text()
            self.assertIn(LABELS["el"]["bids_title"], text)
            self.assertIn(LABELS["el"]["sample"], text)
            page.locator("#run-bids").click()
            page.wait_for_selector("#plan-card:not([hidden])", timeout=10000)
            plan = page.locator("#plan-card").inner_text()
            self.assertIn(LABELS["el"]["bids_worth"], plan)
            self.assertIn("Harrier", plan)
            browser.close()

    def test_top_x_cannot_pass_the_cars_found(self):
        self.find("small")
        bag = self.post("/api/basket/top", {"count": 50})
        self.assertEqual(bag["count"], 1)
        self.assertEqual(bag["found"], 1)

    def test_report_and_favourites_can_add_to_the_basket(self):
        self.find("small")
        car_id = SHEET["small"]["cars"][0]["id"]
        self.post("/api/favourites", {"id": car_id})
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/favourites", wait_until="domcontentloaded")
            page.wait_for_selector("[data-basket]", timeout=15000)
            page.locator("[data-basket]").click()
            page.wait_for_function("() => document.querySelector('[data-basket]').textContent.includes('✓')")
            page.goto(self.base + "/report?id=" + car_id, wait_until="domcontentloaded")
            page.wait_for_selector("[data-basket]", timeout=20000)
            self.assertIn("✓", page.locator("[data-basket]").inner_text())
            self.assertEqual(page.locator("[data-heart]").count(), 1)
            browser.close()
        self.assertEqual(self.get("/api/basket")["ids"], [car_id])


if __name__ == "__main__":
    unittest.main()
