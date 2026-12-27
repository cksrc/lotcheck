"""L1. The real app, called over HTTP. The owner's token file is not used."""
import json, os, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
import banzai
import login
import pages


class ChallengeTests(unittest.TestCase):
    def test_choice_reply_is_not_a_sent_code(self):
        reply = {"data": {"key": "choice-key", "provider": "null", "sign": True}}
        self.assertIsNone(login._challenge(reply))
        self.assertIsNone(login._challenge({"data": {"key": "choice-key", "provider": None}}))

    def test_sent_code_reply_keeps_the_provider(self):
        reply = {"data": {"key": "sent-key", "provider": "whatsApp"}}
        self.assertEqual(login._challenge(reply), {"key": "sent-key", "provider": "whatsApp"})

DATA_GET = ("/api/cars", "/api/ranking", "/api/settings", "/api/listing?url=https://banzai24.com/en/car/JP/01a2afe3-f82d-75cf-bc3c-6071f288f195")


class LoginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.token_path = os.path.join(cls.tmp.name, "token.json")
        login.TOKEN_FILE = cls.token_path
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
        if os.path.exists(self.token_path):
            os.remove(self.token_path)

    def write_token(self, expires_at):
        with open(self.token_path, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": expires_at}, f)

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=10) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def post(self, path, body=None):
        data = json.dumps(body or {}).encode()
        req = urllib.request.Request(self.base + path, data=data, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def assert_signed_out(self):
        status, body = self.get("/api/login")
        self.assertEqual(status, 200)
        self.assertFalse(body["logged_in"])
        for path in DATA_GET:
            status, body = self.get(path)
            self.assertEqual(status, 401, path)
            self.assertEqual(body, {"ok": False, "error": "signed_out"}, path)

    def browser_page(self, path):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + path, wait_until="domcontentloaded")
            page.wait_for_selector("#login-open, #find", timeout=15000)
            shown = {
                "login": page.locator("#login-open").count() > 0,
                "search": page.locator("#find").count() > 0,
                "url": page.url,
            }
            browser.close()
            return shown

    def test_valid_token_is_logged_in(self):
        self.write_token(time.time() + 3600)
        status, body = self.get("/api/login")
        self.assertEqual(status, 200)
        self.assertTrue(body["logged_in"])
        status, cars = self.get("/api/cars")
        self.assertEqual(status, 200)
        self.assertIn("url", cars)

    def test_no_token_is_signed_out(self):
        self.assert_signed_out()
        shown = self.browser_page("/cars")
        self.assertTrue(shown["login"])
        self.assertFalse(shown["search"])

    def test_expired_token_is_signed_out(self):
        self.write_token(time.time() - 10)
        self.assert_signed_out()
        shown = self.browser_page("/cars")
        self.assertTrue(shown["login"])
        self.assertFalse(shown["search"])

    def test_valid_token_on_login_goes_to_search(self):
        self.write_token(time.time() + 3600)
        shown = self.browser_page("/login")
        self.assertTrue(shown["search"])
        self.assertIn("/cars", shown["url"])

    def test_logout_deletes_the_token(self):
        self.write_token(time.time() + 3600)
        status, body = self.post("/api/settings/logout")
        self.assertEqual(status, 200)
        self.assertFalse(body["logged_in"])
        self.assertFalse(os.path.exists(self.token_path))

    def test_other_host_is_refused(self):
        with self.assertRaises(ValueError):
            banzai.download("https://example.com/")

    def test_saved_page_drops_token_and_phone(self):
        dirty = 'Cookie: __uid=secret-token page +35799123412 eyJhbGciOiJIUzI1NiJ9.abc.def'
        clean = pages.scrub(dirty)
        self.assertNotIn("secret-token", clean)
        self.assertNotIn("35799123412", clean)
        self.assertNotIn("eyJhbGciOiJIUzI1NiJ9", clean)


if __name__ == "__main__":
    unittest.main()
