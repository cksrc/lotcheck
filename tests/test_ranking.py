"""R1. Live ranking and favourites from saved search pages. The owner's token file is not used."""
import json, os, re, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
import banzai
import bot
import data
import login
import pages
import search

ANSWERS = json.load(open(os.path.join(pages.RECORDED, "search-answers.json"), encoding="utf-8"))
SHEET = json.load(open(os.path.join(pages.RECORDED, "ranking-answers.json"), encoding="utf-8"))
INDEX = json.load(open(os.path.join(pages.RECORDED, "search-index.json"), encoding="utf-8"))


def saved_download(url, token=None):
    name = INDEX.get(url)
    if name:
        return pages.load(name)
    if url.endswith("/car/JP/01a2b0f6-9e56-774d-bc9f-18e8485e5d13"):
        return pages.load("car.html")
    raise AssertionError("no saved page for this address")


def auction_when(where):
    found = re.search(r"(\d{2})\.(\d{2})\.(\d{4})(?:\s+(\d{2}):(\d{2}))?", where or "")
    if not found:
        return ""
    day, month, year, hour, minute = found.groups()
    return "%s-%s-%s %s:%s" % (year, month, day, hour or "00", minute or "00")


class RankingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.token_path = os.path.join(cls.tmp.name, "token.json")
        cls.fav_path = os.path.join(cls.tmp.name, "favourites.json")
        login.TOKEN_FILE = cls.token_path
        data.FAVOURITES = cls.fav_path
        data.BASKET = os.path.join(cls.tmp.name, "basket.json")
        data.REPORTS = os.path.join(cls.tmp.name, "reports")
        data.STOCK_FILE = os.path.join(cls.tmp.name, "stock.json")
        data.SETTINGS_FILE = os.path.join(cls.tmp.name, "settings.json")
        cls.real_download = banzai.download
        cls.real_image = banzai.download_image
        cls.real_ai = data._ai_open
        banzai.download = saved_download
        banzai.download_image = lambda url, token=None: (b"\xff\xd8\xff", "image/jpeg")
        data._ai_open = lambda request, timeout=30: (_ for _ in ()).throw(OSError("offline"))
        cls.real_recall = data._recall_open
        data._recall_open = lambda url: (_ for _ in ()).throw(OSError("offline"))
        search.PAUSE = 0
        cls.real_sleep = bot.time.sleep
        bot.time.sleep = lambda seconds: None
        app.Handler.log_message = lambda *args: None
        cls.start_server()

    @classmethod
    def tearDownClass(cls):
        cls.stop_server()
        banzai.download = cls.real_download
        banzai.download_image = cls.real_image
        data._ai_open = cls.real_ai
        data._recall_open = cls.real_recall
        bot.time.sleep = cls.real_sleep
        cls.tmp.cleanup()

    @classmethod
    def start_server(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def stop_server(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self):
        search._pages.clear()
        search._session.update(cars=[], found=None, incomplete=False, urls=[], form=None, searches=[])
        search.BUDGET = 40
        if os.path.exists(self.fav_path):
            os.remove(self.fav_path)
        data._report_jobs.clear()
        data._report_cars.clear()
        data._halt_after = None
        data.clear_saved_reports()
        with open(self.token_path, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=20) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def post(self, path, body):
        data_body = json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data_body, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def find(self, key):
        status, body = self.post("/api/find", {"urls": [ANSWERS[key]["url"]]})
        self.assertEqual(status, 200)
        return body

    def ranking(self):
        status, body = self.get("/api/ranking")
        self.assertEqual(status, 200)
        return body

    def test_no_search_yet_is_not_an_empty_table(self):
        body = self.ranking()
        self.assertFalse(body["searched"])
        self.assertIsNone(body["found"])
        self.assertEqual(body["cars"], [])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/ranking", wait_until="domcontentloaded")
            page.wait_for_selector(".empty-state", timeout=15000)
            text = page.locator("#page").inner_text()
            self.assertIn("Δεν έχεις κάνει αναζήτηση ακόμα.", text)
            self.assertEqual(page.locator(".empty-state a").get_attribute("href"), "/cars")
            self.assertEqual(page.locator(".empty-state a").inner_text(), "Αναζήτηση")
            self.assertEqual(page.locator(".weights, .bid-table, .basket-bar").count(), 0)
            page.locator(".empty-state a").click()
            page.wait_for_selector("#find", timeout=15000)
            browser.close()

    def test_a_search_with_no_cars_is_not_the_no_search_message(self):
        search._session.update(cars=[], found=0, incomplete=False, urls=["https://banzai24.com/"], form=None, searches=[])
        body = self.ranking()
        self.assertTrue(body["searched"])
        self.assertEqual(body["found"], 0)
        self.assertEqual(body["cars"], [])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/ranking", wait_until="domcontentloaded")
            page.wait_for_selector(".bid-table", timeout=15000)
            text = page.locator("#page").inner_text()
            self.assertNotIn("Δεν έχεις κάνει αναζήτηση ακόμα.", text)
            self.assertEqual(page.locator(".weights").count(), 0)
            self.assertEqual(page.locator("#bid-rows tr").count(), 0)
            browser.close()

    def test_ranking_with_cars_keeps_the_table_and_the_sliders(self):
        self.find("small")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/ranking", wait_until="domcontentloaded")
            page.wait_for_selector("#bid-rows tr", timeout=15000)
            self.assertEqual(page.locator("#bid-rows tr").count(), 1)
            self.assertEqual(page.locator(".weights").count(), 1)
            self.assertFalse(page.locator("#w-need").is_disabled())
            self.assertNotIn("Δεν έχεις κάνει αναζήτηση ακόμα.", page.locator("#page").inner_text())
            browser.close()

    def test_ranking_ids_and_facts_match_the_answer_sheet(self):
        self.find("many")
        body = self.ranking()
        self.assertFalse(body["sample"])
        self.assertTrue(body["scored"])
        self.assertEqual(sorted(car["id"] for car in body["cars"]), sorted(ANSWERS["many"]["ids"]))
        by_id = {car["id"]: car for car in body["cars"]}
        for row in SHEET["many"]["cars"]:
            car = by_id[row["id"]]
            self.assertEqual(car["year"], row["year"], row["id"])
            self.assertEqual(car["mileage"], row["mileage"], row["id"])
            self.assertEqual(car["grade"], row["grade"], row["id"])
            self.assertTrue(car["why"])
            self.assertIsNone(car["yen"])
            self.assertIsNone(car["eur"])
            self.assertIsInstance(car["score"], int)
        scores = [car["score"] for car in body["cars"] if car.get("verdict_key") != "avoid"]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_hidden_grade_shows_as_hidden(self):
        self.find("small")
        body = self.ranking()
        self.assertEqual(len(body["cars"]), 1)
        car = body["cars"][0]
        self.assertEqual(car["id"], SHEET["small"]["cars"][0]["id"])
        self.assertEqual(car["year"], "2018")
        self.assertEqual(car["mileage"], "151 000 km")
        self.assertEqual(car["grade"], "")
        self.assertTrue(car["grade_hidden"])
        self.assertNotIn("4.5", json.dumps(car))
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/ranking", wait_until="domcontentloaded")
            page.wait_for_selector("#bid-rows tr", timeout=15000)
            text = page.locator("#page").inner_text()
            self.assertIn("βαθμός κρυφός", text)
            self.assertIn("2018", text)
            self.assertIn("151 000 km", text)
            self.assertRegex(row_score := page.locator("#bid-rows tr").first.locator("td").first.inner_text(), r"^\d+$")
            self.assertNotIn("Harrier", text)
            self.assertNotIn("4.5", text)
            self.assertFalse(page.locator("#w-need").is_disabled())
            self.assertFalse(page.locator("#apply-weights").is_disabled())
            row = page.locator("#bid-rows tr").first
            self.assertIn("σκορ", row.locator("td").nth(1).inner_text())
            self.assertEqual(row.locator("td").nth(2).inner_text().strip(), "Χωρίς έλεγχο")
            self.assertIn("+ Στην ανάλυση", row.inner_text())
            browser.close()

    def test_more_cars_reaches_the_full_count(self):
        self.find("many")
        body = self.ranking()
        self.assertEqual(len(body["cars"]), 30)
        self.assertEqual(body["more_count"], 10)
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/ranking", wait_until="domcontentloaded")
            page.wait_for_selector("#more-cars", timeout=15000)
            self.assertEqual(page.locator("#bid-rows tr").count(), 20)
            self.assertIn("Άλλα 10", page.locator("#more-cars").inner_text())
            page.locator("#more-cars").click()
            page.wait_for_function("() => document.querySelectorAll('#bid-rows tr').length === 30")
            self.assertEqual(page.locator("#bid-rows tr").count(), 30)
            self.assertEqual(page.locator("#more-cars").count(), 0)
            browser.close()

    def test_favourite_survives_a_restart(self):
        self.find("small")
        car_id = SHEET["small"]["cars"][0]["id"]
        status, saved = self.post("/api/favourites", {"id": car_id})
        self.assertEqual(status, 200)
        self.assertTrue(saved["ok"])
        self.assertEqual(saved["ids"], [car_id])
        self.stop_server()
        search._pages.clear()
        search._session.update(cars=[], found=None, incomplete=False, urls=[], form=None, searches=[])
        self.start_server()
        status, body = self.get("/api/favourites")
        self.assertEqual(status, 200)
        self.assertEqual(body["ids"], [car_id])
        self.assertEqual(len(body["cars"]), 1)
        self.assertEqual(body["cars"][0]["id"], car_id)
        self.assertEqual(body["cars"][0]["year"], "2018")
        self.assertEqual(body["cars"][0]["mileage"], "151 000 km")
        self.assertTrue(body["cars"][0]["grade_hidden"])
        ranking = self.ranking()
        self.assertEqual(ranking["cars"], [])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/favourites", wait_until="domcontentloaded")
            page.wait_for_selector(".car-title", timeout=15000)
            text = page.locator("#page").inner_text()
            self.assertIn("TOYOTA AQUA, G", text)
            self.assertIn("βαθμός κρυφός", text)
            self.assertNotIn("Harrier", text)
            browser.close()

    def test_new_search_replaces_the_table(self):
        self.find("many")
        first = self.ranking()
        self.assertEqual(len(first["cars"]), 30)
        self.find("small")
        second = self.ranking()
        self.assertEqual([car["id"] for car in second["cars"]], [SHEET["small"]["cars"][0]["id"]])
        self.assertEqual(second["more_count"], 0)
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/ranking", wait_until="domcontentloaded")
            page.wait_for_selector("#bid-rows tr", timeout=15000)
            self.assertEqual(page.locator("#bid-rows tr").count(), 1)
            text = page.locator("#page").inner_text()
            self.assertIn("TOYOTA AQUA, G", text)
            self.assertNotIn("Harrier", text)
            browser.close()

    def test_live_car_report_does_not_stay_on_loading(self):
        self.find("small")
        car_id = SHEET["small"]["cars"][0]["id"]
        status, body = self.post("/api/report", {"id": car_id})
        self.assertEqual(status, 200)
        for _ in range(40):
            if body.get("status") != "loading":
                break
            time.sleep(0.05)
            status, body = self.get("/api/report?id=" + car_id)
        self.assertEqual(body["status"], "ready")
        self.assertEqual(body["title"], "TOYOTA AQUA, G")
        self.assertFalse(body["sample"])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/report?id=" + car_id, wait_until="domcontentloaded")
            page.wait_for_selector("h1", timeout=15000)
            text = page.locator("#page").inner_text()
            self.assertIn("Toyota Aqua G", text)
            self.assertNotIn("Ετοιμάζουμε την αναφορά.", text)
            self.assertNotIn("Harrier", text)
            self.assertEqual(page.locator(".sample-tag").count(), 0)
            browser.close()

    def test_saved_ranking_answers_hold_no_secret(self):
        self.assertFalse(pages.holds_secret(json.dumps(SHEET)))


if __name__ == "__main__":
    unittest.main()
