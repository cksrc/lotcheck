"""F2. Earlier auctions and risk flags from saved banzai24 pages. The owner's token file is not used."""
import json, os, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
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

ANSWERS = json.load(open(os.path.join(pages.RECORDED, "history-answers.json"), encoding="utf-8"))
INDEX = json.load(open(os.path.join(pages.RECORDED, "history-index.json"), encoding="utf-8"))
DOWNLOADS = []


def saved_download(url, token=None):
    DOWNLOADS.append(url)
    name = INDEX.get(url)
    if not name:
        raise AssertionError("no saved page for this history address")
    return pages.load(name)


class HistoryTests(unittest.TestCase):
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
        cls.real_sleep = bot.time.sleep
        banzai.download = saved_download
        bot.time.sleep = lambda seconds: None
        cls.real_ai = data._ai_open
        data._ai_open = lambda request, timeout=30: (_ for _ in ()).throw(OSError("offline"))
        cls.real_recall = data._recall_open
        data._recall_open = lambda url: (_ for _ in ()).throw(OSError("offline"))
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
        bot.time.sleep = cls.real_sleep
        data._ai_open = cls.real_ai
        data._recall_open = cls.real_recall
        cls.tmp.cleanup()

    def setUp(self):
        DOWNLOADS.clear()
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

    def page_text(self, url):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/report?url=" + url, wait_until="domcontentloaded")
            page.wait_for_selector("h1", timeout=15000)
            text = page.locator("#page").inner_text()
            rows = page.locator(".auction-row").count() - 1
            hrefs = page.locator(".finding a").evaluate_all("els => els.map(a => a.href)")
            browser.close()
        return text, rows, hrefs

    def test_three_earlier_auctions_match(self):
        car = ANSWERS["vitz"]
        report = self.wait_report({"url": car["url"]})
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["title"], car["title"])
        self.assertEqual(len(report["earlier"]), 3)
        for got, want in zip(report["earlier"], car["earlier"]):
            self.assertEqual(got["date"], want["date"])
            self.assertEqual(got["house"], want["house"])
            self.assertEqual(got["grade"], want["grade"])
            self.assertIn(got["price_kind"], ("start", "last"))
            self.assertTrue(got["price"])
        text, rows, hrefs = self.page_text(car["url"])
        self.assertEqual(rows, len(car["earlier"]))
        self.assertIn("μόνο εκκίνηση ¥", text)
        self.assertIn("Τελευταίο bid", text)
        self.assertIn("πουλήθηκε", text)
        self.assertIn("δεν πουλήθηκε", text)
        for want in car["earlier"]:
            self.assertIn(want["date"], text)
            self.assertIn(want["house"], text)
        self.assertIn("¥100.000", text)
        self.assertIn("¥416.000", text)
        self.assertIn("¥392.000", text)
        self.assertNotIn("¥530.000", text)
        self.assertNotIn("Τιμή στην Κύπρο", text)
        self.assertNotIn("Πρώτη φορά σε δημοπρασία.", text)
        self.assertTrue(any("toyota.co.jp/recall-search" in href for href in hrefs))

    def test_grade_change_shows_both_grades(self):
        car = ANSWERS["impreza"]
        report = self.wait_report({"url": car["url"]})
        self.assertEqual(report["status"], "ready")
        flags = " ".join(report["flags"])
        for grade in car["grades"]:
            self.assertIn(grade, flags)
        text, rows, hrefs = self.page_text(car["url"])
        self.assertIn(car["grades"][0], text)
        self.assertIn(car["grades"][1], text)
        self.assertTrue(any("subaru.co.jp" in href for href in hrefs))
        self.assertNotIn("Τιμή στην Κύπρο", text)

    def test_first_time_car_shows_no_earlier_rows(self):
        car = ANSWERS["prius"]
        report = self.wait_report({"url": car["url"]})
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["earlier"], [])
        self.assertFalse(report["history_incomplete"])
        text, rows, hrefs = self.page_text(car["url"])
        self.assertEqual(rows, 0)
        self.assertIn("Πρώτη φορά σε δημοπρασία.", text)
        self.assertTrue(any("toyota.co.jp/recall-search" in href for href in hrefs))
        self.assertNotIn("Τιμή στην Κύπρο", text)

    def test_lookalike_with_another_chassis_is_not_counted(self):
        car = ANSWERS["prius"]
        report = self.wait_report({"url": car["url"]})
        blob = json.dumps(report)
        self.assertEqual(report["earlier"], [])
        self.assertNotIn(car["lookalike_id"], blob)
        self.assertNotIn(car["lookalike_house"], blob)
        self.assertNotIn(car["lookalike_date"], blob)
        self.assertIn(car["lookalike_id"], "".join(DOWNLOADS))

    def test_incomplete_history_does_not_say_first_time(self):
        car = ANSWERS["aqua"]
        report = self.wait_report({"url": car["url"]})
        self.assertEqual(report["status"], "ready")
        self.assertTrue(report["history_incomplete"])
        self.assertEqual(report["earlier"], [])
        text = json.dumps(report, ensure_ascii=False)
        self.assertIn("Λείπουν ημερομηνίες", text)
        self.assertIn("10.10.2026", text)
        self.assertNotIn("Πρώτη φορά", text)
        self.assertNotIn("first time", text.lower())
        page, rows, hrefs = self.page_text(car["url"])
        self.assertEqual(rows, 0)
        self.assertIn("Λείπουν ημερομηνίες", page)
        self.assertIn("10.10.2026", page)
        self.assertNotIn("Πρώτη φορά σε δημοπρασία.", page)

    def test_saved_history_pages_hold_no_secret(self):
        for name in sorted(set(INDEX.values())):
            self.assertFalse(pages.holds_secret(pages.load(name)), name)
        self.assertFalse(pages.holds_secret(json.dumps(ANSWERS)))


if __name__ == "__main__":
    unittest.main()
