"""S1. Search counts from saved banzai24 pages. The owner's token file is not used."""
import json, os, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
import banzai
import login
import pages
import search

ANSWERS = json.load(open(os.path.join(pages.RECORDED, "search-answers.json"), encoding="utf-8"))
INDEX = json.load(open(os.path.join(pages.RECORDED, "search-index.json"), encoding="utf-8"))


def saved_download(url, token=None):
    name = INDEX.get(url)
    if not name:
        raise AssertionError("no saved page for this search address")
    return pages.load(name)


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.token_path = os.path.join(cls.tmp.name, "token.json")
        login.TOKEN_FILE = cls.token_path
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
        search._session.update(cars=[], found=None, incomplete=False, urls=[])
        search.BUDGET = 40
        with open(self.token_path, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)

    def post(self, path, body):
        data = json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def find(self, key):
        return self.post("/api/find", {"urls": [ANSWERS[key]["url"]]})

    def test_small_search_matches_the_answer_sheet(self):
        status, body = self.find("small")
        self.assertEqual(status, 200)
        self.assertEqual(body["found"], ANSWERS["small"]["found"])
        self.assertFalse(body["incomplete"])
        self.assertEqual(sorted(car["id"] for car in search.session()["cars"]), ANSWERS["small"]["ids"])

    def test_search_over_20_counts_each_lot_once(self):
        status, body = self.find("many")
        self.assertEqual(status, 200)
        self.assertGreater(body["found"], 20)
        self.assertEqual(body["found"], len(ANSWERS["many"]["ids"]))
        self.assertEqual(body["found"], len(set(ANSWERS["many"]["ids"])))
        self.assertEqual(sorted(car["id"] for car in search.session()["cars"]), ANSWERS["many"]["ids"])

    def test_no_results_is_zero_and_hides_the_ranking_button(self):
        status, body = self.find("none")
        self.assertEqual(status, 200)
        self.assertEqual(body["found"], 0)
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/cars", wait_until="domcontentloaded")
            page.wait_for_selector("#find", timeout=15000)
            self.assertIn("0", page.locator("#found-count").inner_text())
            self.assertTrue(page.locator("#score-them").is_hidden())
            browser.close()

    def test_cap_says_the_result_is_incomplete(self):
        search.BUDGET = 2
        status, body = self.find("many")
        self.assertEqual(status, 200)
        self.assertTrue(body["incomplete"])

    def test_signed_out_find_is_not_zero(self):
        os.remove(self.token_path)
        status, body = self.find("small")
        self.assertEqual(status, 401)
        self.assertEqual(body, {"ok": False, "error": "signed_out"})
        self.assertNotIn("found", body)

    def test_cars_page_does_not_show_the_sample_count(self):
        search._session.update(cars=[], found=None, incomplete=False, urls=[])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/cars", wait_until="domcontentloaded")
            page.wait_for_selector("#find", timeout=15000)
            self.assertTrue(page.locator("#found-bar").is_hidden())
            self.assertNotIn("46", page.locator("#page").inner_text())
            browser.close()

    def test_saved_pages_hold_no_secret(self):
        for name in INDEX.values():
            self.assertFalse(pages.holds_secret(pages.load(name)), name)


if __name__ == "__main__":
    unittest.main()
