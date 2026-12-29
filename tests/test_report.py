"""F1. Live car report from a saved banzai24 car page. The owner's token file is not used."""
import json, os, sys, tempfile, threading, time, unittest, unittest.mock, urllib.error, urllib.request
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
import banzai
import data
import bot
import login
import pages

ANSWERS = json.load(open(os.path.join(pages.RECORDED, "car-answers.json"), encoding="utf-8"))
INDEX = json.load(open(os.path.join(pages.RECORDED, "history-index.json"), encoding="utf-8"))
SOLD = {
    "url": "https://banzai24.com/en/car/JP/01a29d07-7f65-7a62-9357-1eac9bfd912e",
    "id": "01a29d07-7f65-7a62-9357-1eac9bfd912e",
    "title": "TOYOTA AQUA, CROSSOVER GRAM",
    "year": "2018.09",
    "mileage": "150 975 km",
    "color": "White",
    "grade": "3.5",
    "auction": "ARAI Bayside",
    "photos": 9,
}
SHARE = {
    "url": "https://banzai24.com/en/car/share/01a2ac82-e001-712b-b8d4-4d1d50dece27",
    "car_url": "https://banzai24.com/en/car/JP/01a2a5d0-eb98-73d9-97ca-38e10cca76e1",
    "id": "01a2a5d0-eb98-73d9-97ca-38e10cca76e1",
    "title": "TOYOTA HARRIER, PHEV Z 4WD",
    "year": "2023.04",
    "mileage": "17 000 km",
    "color": "Black",
    "grade": "4.5",
    "auction": "TAA Yokohama",
    "photos": 14,
}
# Only the share page was saved. It shows the same car, so it also stands in for the car's own page.
SAVED = {**INDEX, SHARE["url"]: "share.html", SHARE["car_url"]: "share.html"}
DOWNLOADS = []


def saved_download(url, token=None):
    DOWNLOADS.append(url)
    name = SAVED.get(url)
    if not name:
        raise AssertionError("no saved page for this car address")
    return pages.load(name)


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.token_path = os.path.join(cls.tmp.name, "token.json")
        cls.fav_path = os.path.join(cls.tmp.name, "favourites.json")
        login.TOKEN_FILE = cls.token_path
        data.FAVOURITES = cls.fav_path
        data.BASKET = os.path.join(cls.tmp.name, "basket.json")
        data.REPORTS = os.path.join(cls.tmp.name, "reports")
        cls.real_download = banzai.download
        cls.real_image = banzai.download_image
        banzai.download = saved_download
        bot.time.sleep = lambda seconds: None
        cls.real_ai = data._ai_open
        data._ai_open = lambda request, timeout=30: (_ for _ in ()).throw(OSError("offline"))
        cls.real_recall = data._recall_open
        data._recall_open = lambda url: (_ for _ in ()).throw(OSError("offline"))
        banzai.download_image = lambda url, token=None: (_ for _ in ()).throw(ValueError("only https://banzai24.com/ is fetched")) if not str(url).startswith("https://banzai24.com/api/image-service/") else (b"\xff\xd8\xff", "image/jpeg")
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
        data._ai_open = cls.real_ai
        data._recall_open = cls.real_recall
        cls.tmp.cleanup()

    def setUp(self):
        DOWNLOADS.clear()
        data._report_jobs.clear()
        data._report_cars.clear()
        data._halt_after = None
        data.clear_saved_reports()
        if os.path.exists(self.fav_path):
            os.remove(self.fav_path)
        with open(self.token_path, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=20) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def post(self, path, body):
        raw = json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=raw, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def wait_report(self, body):
        status, report = self.post("/api/report", body)
        self.assertEqual(status, 200)
        for _ in range(80):
            if report.get("status") != "loading":
                return report
            time.sleep(0.05)
            query = []
            if body.get("id"):
                query.append("id=" + body["id"])
            if body.get("url"):
                query.append("url=" + urllib.request.quote(body["url"], safe=""))
            status, report = self.get("/api/report?" + "&".join(query))
            self.assertEqual(status, 200)
        self.fail("report stayed loading")

    def test_saved_car_page_matches_the_answer_sheet(self):
        report = self.wait_report({"id": ANSWERS["id"], "url": ANSWERS["url"]})
        self.assertEqual(report["status"], "ready")
        self.assertFalse(report["sample"])
        self.assertEqual(report["title"], ANSWERS["title"])
        self.assertEqual(report["year"], ANSWERS["year"])
        self.assertEqual(report["mileage"], ANSWERS["mileage"])
        self.assertEqual(report["color"], ANSWERS["color"])
        self.assertEqual(report["grade"], ANSWERS["grade"])
        self.assertEqual(report["auction"], ANSWERS["auction"])
        self.assertEqual(len(report["photos"]), ANSWERS["photos"])
        self.assertTrue(report["sheet_url"].startswith("https://banzai24.com/"))
        self.assertNotIn("Harrier", json.dumps(report))
        self.assertIsNone(report["score"])

    def test_pasted_link_and_eye_give_the_same_report(self):
        by_id = self.wait_report({"id": ANSWERS["id"]})
        data._report_jobs.clear()
        by_url = self.wait_report({"url": ANSWERS["url"]})
        for key in ("car_id", "title", "year", "mileage", "color", "grade", "auction", "sheet_url"):
            self.assertEqual(by_id[key], by_url[key], key)
        self.assertEqual(by_id["photos"], by_url["photos"])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/report?id=" + ANSWERS["id"], wait_until="domcontentloaded")
            page.wait_for_selector("h1", timeout=15000)
            eye = page.locator("#page").inner_text()
            page.goto(self.base + "/report?url=" + ANSWERS["url"], wait_until="domcontentloaded")
            page.wait_for_selector("h1", timeout=15000)
            pasted = page.locator("#page").inner_text()
            self.assertIn(data._heading(ANSWERS["title"]), eye)
            self.assertIn(data._heading(ANSWERS["title"]), pasted)
            self.assertIn(ANSWERS["year"], eye)
            self.assertIn("χλμ", eye)
            self.assertNotIn(" km", eye)
            self.assertIn("βαθμός R", eye)
            self.assertIn(ANSWERS["auction"], eye)
            self.assertEqual(page.locator(".sheet-image").count(), 1)
            self.assertNotIn("Harrier", eye)
            self.assertEqual(page.locator(".sample-tag").count(), 0)
            browser.close()

    def test_other_host_photo_is_refused(self):
        with self.assertRaises(ValueError):
            banzai.download_image("https://example.com/photo.jpg")
        status, body = self.get("/api/photo?url=" + urllib.request.quote("https://example.com/photo.jpg", safe=""))
        self.assertEqual(status, 404)
        self.assertEqual(DOWNLOADS, [])

    def test_other_host_is_refused_with_no_request(self):
        status, body = self.post("/api/report", {"url": "https://example.com/car"})
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "missing")
        self.assertEqual(DOWNLOADS, [])

    def test_paste_check_names_the_problem(self):
        cases = (
            (ANSWERS["url"], ""),
            (SOLD["url"], ""),
            ("https://example.com/en/car/JP/" + ANSWERS["id"], "wrong_site"),
            ("https://banzai24.com.example.com/en/car/JP/" + ANSWERS["id"], "wrong_site"),
            ("http://banzai24.com/en/car/JP/" + ANSWERS["id"], "wrong_site"),
            ("", "wrong_site"),
            ("https://banzai24.com/", "not_car"),
            ("https://banzai24.com/en/TOYOTA/AQUA", "not_car"),
            ("https://banzai24.com/en/car/JP/not-an-id", "not_car"),
            ("https://banzai24.com/en/car/share/not-an-id", "not_car"),
            ("https://banzai24.com/en/car/share/", "not_car"),
            ("https://example.com/en/car/share/" + SHARE["id"], "wrong_site"),
        )
        for url, problem in cases:
            status, body = self.post("/api/lot-url", {"url": url})
            self.assertEqual(status, 200)
            self.assertEqual((body["ok"], body["error"]), (not problem, problem), url)
        self.assertEqual(DOWNLOADS, [])

    def test_paste_bar_shows_the_matching_message(self):
        words = data.labels()
        self.assertNotEqual(words["cars_wrong_site"], words["cars_not_car"])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/cars", wait_until="domcontentloaded")
            page.wait_for_selector("#one-link", timeout=15000)
            for url, label in (("https://example.com/car", "cars_wrong_site"),
                               ("https://banzai24.com/en/TOYOTA/AQUA", "cars_not_car")):
                page.fill("#one-link", url)
                with page.expect_response("**/api/lot-url"):
                    page.click("#one-go")
                page.wait_for_function("text => document.getElementById('one-err').textContent === text", arg=words[label])
                self.assertTrue(page.locator("#one-err").is_visible())
            self.assertEqual(DOWNLOADS, [])
            page.fill("#one-link", ANSWERS["url"])
            page.click("#one-go")
            page.wait_for_url("**/report?url=*")
            page.wait_for_selector("h1", timeout=15000)
            self.assertIn(data._heading(ANSWERS["title"]), page.locator("#page").inner_text())
            browser.close()

    def test_sold_car_link_gives_a_report(self):
        self.assertRegex(pages.load(INDEX[SOLD["url"]]), r">Sold<")
        report = self.wait_report({"url": SOLD["url"]})
        self.assertEqual(report["status"], "ready")
        self.assertFalse(report["sample"])
        for key in ("title", "year", "mileage", "color", "grade", "auction"):
            self.assertEqual(report[key], SOLD[key], key)
        self.assertEqual(report["car_id"], SOLD["id"])
        self.assertEqual(len(report["photos"]), SOLD["photos"])
        self.assertEqual(DOWNLOADS[0], SOLD["url"])

    def test_share_link_leads_to_its_car(self):
        status, body = self.post("/api/lot-url", {"url": SHARE["url"]})
        self.assertEqual((status, body), (200, {"ok": True, "error": "", "url": SHARE["car_url"]}))
        self.assertEqual(DOWNLOADS, [SHARE["url"]])
        report = self.wait_report({"url": body["url"]})
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["car_id"], SHARE["id"])
        self.assertEqual(report["lot_url"], SHARE["car_url"])
        for key in ("title", "year", "mileage", "color", "grade", "auction"):
            self.assertEqual(report[key], SHARE[key], key)
        self.assertEqual(len(report["photos"]), SHARE["photos"])

    def test_share_link_opens_the_report_from_the_paste_bar(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/cars", wait_until="domcontentloaded")
            page.wait_for_selector("#one-link", timeout=15000)
            page.fill("#one-link", SHARE["url"])
            page.click("#one-go")
            page.wait_for_url("**/report?url=*" + SHARE["id"])
            page.wait_for_selector("h1", timeout=15000)
            self.assertIn(data._heading(SHARE["title"]), page.locator("#page").inner_text())
            browser.close()

    def test_share_link_without_a_car_is_refused(self):
        def offline(url, token=None):
            raise urllib.error.URLError("offline")
        ended = lambda url, token=None: pages.load("car-removed.html")
        for download, problem in ((ended, "removed"), (offline, "unreachable")):
            with unittest.mock.patch.object(banzai, "download", download):
                status, body = self.post("/api/lot-url", {"url": SHARE["url"]})
            self.assertEqual((status, body["ok"], body["error"]), (200, False, problem))

    def test_removed_car_gives_a_clear_message(self):
        report = self.wait_report({"url": ANSWERS["removed_url"]})
        self.assertEqual(report["status"], "missing")
        self.assertEqual(report["error"], "removed")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/report?url=" + ANSWERS["removed_url"], wait_until="domcontentloaded")
            page.wait_for_selector(".listing-err", timeout=15000)
            text = page.locator("#page").inner_text()
            self.assertIn("Αυτό το αυτοκίνητο δεν είναι πια στη δημοπρασία.", text)
            self.assertNotIn("Harrier", text)
            browser.close()

    def test_saved_car_pages_hold_no_secret(self):
        self.assertFalse(pages.holds_secret(pages.load("car.html")))
        self.assertFalse(pages.holds_secret(pages.load("car-removed.html")))
        self.assertFalse(pages.holds_secret(json.dumps(ANSWERS)))
        for name in sorted(set(SAVED.values())):
            self.assertFalse(pages.holds_secret(pages.load(name)), name)


if __name__ == "__main__":
    unittest.main()
