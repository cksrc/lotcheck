"""One saved report on a local server in a browser. Nothing may leave the machine."""
import json, os, sys, tempfile, threading, time, unittest, unittest.mock
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))

import app
import banzai
import data
import login

FIXTURES = os.path.join(ROOT, "tests", "fixtures")
OLD = os.path.join(FIXTURES, "report-harrier-r.json")
NEW = os.path.join(FIXTURES, "report-harrier-r-one-list.json")
WORDS = data.labels("el")


def saved(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class ReportPage(unittest.TestCase):
    def setUp(self):
        self.outside = []

        def blocked(name):
            def call(*args, **kwargs):
                self.outside.append(name)
                raise OSError("blocked in tests")
            return call

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        place = lambda name: os.path.join(tmp.name, name)
        for target, name, value in (
                (banzai, "download", blocked("download")), (banzai, "download_image", blocked("image")),
                (data, "_recall_open", blocked("recall")), (data, "_ai_open", blocked("ai")),
                (data, "REPORTS", place("reports")), (data, "FAVOURITES", place("favourites.json")), (data, "BASKET", place("basket.json")),
                (data, "SETTINGS_FILE", place("settings.json")), (login, "TOKEN_FILE", place("token.json")), (app.Handler, "log_message", lambda *args: None)):
            patch = unittest.mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        for box in (data._report_jobs, data._report_cars):
            box.clear()
            self.addCleanup(box.clear)
        os.makedirs(data.REPORTS)
        with open(login.TOKEN_FILE, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)

    def browse(self):
        from playwright.sync_api import sync_playwright
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.base = "http://127.0.0.1:%d" % httpd.server_address[1]
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        play = sync_playwright().start()
        self.addCleanup(play.stop)
        browser = play.chromium.launch()
        self.addCleanup(browser.close)
        self.page = browser.new_page()

        def local_only(route):
            url = route.request.url
            route.continue_() if url.startswith(self.base) and "/api/photo" not in url else route.abort()

        self.page.route("**/*", local_only)
        return self.page

    def open_report(self, record):
        """The page of a saved report, drawn without a request or a call to the model."""
        with open(os.path.join(data.REPORTS, record["lot_id"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False)
        page = getattr(self, "page", None) or self.browse()
        page.goto(self.base + "/report?id=" + record["lot_id"], wait_until="domcontentloaded")
        page.wait_for_selector("#print-report", timeout=20000)
        self.assertEqual(self.outside, [])
        self.assertEqual(data._report_jobs, {})
        return page

    def rows(self, selector):
        return [[cell.strip() for cell in row.locator("th, td").all_inner_texts()] for row in self.page.locator(selector).all()]
