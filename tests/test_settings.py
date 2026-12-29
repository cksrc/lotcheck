"""SE1. Real AI connection. The key stays in a temporary .env and is never returned."""
import io, json, os, stat, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
import data
import login

LOGS = []
SENT = []
KEY = "test-key-1234"


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def fake_open(request, timeout=30):
    SENT.append(request)
    key = request.get_header("X-api-key") or request.headers.get("X-api-key")
    if key != KEY:
        raw = json.dumps({"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}}).encode()
        raise urllib.error.HTTPError(request.full_url, 401, "Unauthorized", hdrs=None, fp=io.BytesIO(raw))
    return FakeResponse(json.dumps({"content": [{"type": "text", "text": "OK"}]}).encode())


class SettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.token_path = os.path.join(cls.tmp.name, "token.json")
        cls.settings_path = os.path.join(cls.tmp.name, "settings.json")
        cls.env_path = os.path.join(cls.tmp.name, ".env")
        login.TOKEN_FILE = cls.token_path
        data.SETTINGS_FILE = cls.settings_path
        data.ENV_FILE = cls.env_path
        cls.real_open = data._ai_open
        data._ai_open = fake_open
        app.Handler.log_message = lambda handler, fmt, *args: LOGS.append(fmt % args)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        data._ai_open = cls.real_open
        cls.tmp.cleanup()

    def setUp(self):
        LOGS.clear()
        SENT.clear()
        for path in (self.settings_path, self.env_path):
            if os.path.exists(path):
                os.remove(path)
        with open(self.token_path, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=20) as r:
            return r.status, json.loads(r.read().decode())

    def post(self, path, body):
        raw = json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=raw, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode())

    def save_key(self, key):
        return self.post("/api/settings", {"provider": "Anthropic Claude", "model": "claude-sonnet-5-6", "key": key})

    def test_key_appears_in_no_api_answer_and_no_log_line(self):
        status, saved = self.save_key(KEY)
        self.assertEqual(status, 200)
        self.assertTrue(saved["ok"])
        self.assertNotIn(KEY, json.dumps(saved))
        self.assertEqual(saved["ai_key_masked"], "••••••••••••••••1234")
        status, shown = self.get("/api/settings")
        self.assertEqual(status, 200)
        self.assertNotIn(KEY, json.dumps(shown))
        self.assertEqual(shown["ai_key_masked"], "••••••••••••••••1234")
        status, tested = self.post("/api/settings/test", {})
        self.assertEqual(status, 200)
        self.assertNotIn(KEY, json.dumps(tested))
        self.assertTrue(os.path.isfile(self.env_path))
        self.assertEqual(stat.S_IMODE(os.stat(self.env_path).st_mode), 0o600)
        with open(self.env_path, encoding="utf-8") as f:
            env_text = f.read()
        self.assertIn("ANTHROPIC_API_KEY=" + KEY, env_text)
        if os.path.exists(self.settings_path):
            with open(self.settings_path, encoding="utf-8") as f:
                stored = f.read()
            self.assertNotIn(KEY, stored)
        self.assertFalse(any(KEY in line for line in LOGS))

    def test_wrong_key_fails_with_the_provider_message(self):
        self.save_key("wrong-key-0000")
        status, tested = self.post("/api/settings/test", {})
        self.assertEqual(status, 200)
        self.assertFalse(tested["ok"])
        self.assertEqual(tested["error"], "invalid x-api-key")
        self.assertNotIn("wrong-key-0000", json.dumps(tested))

    def test_edited_prompt_is_the_text_that_gets_sent(self):
        self.save_key(KEY)
        edited = "Edited plan prompt for the test."
        status, saved = self.post("/api/settings/prompt", {"id": "plan", "text": edited})
        self.assertEqual(status, 200)
        self.assertEqual(saved["prompts"]["plan"], edited)
        result = data.send_prompt("plan")
        self.assertTrue(result["ok"])
        self.assertEqual(len(SENT), 1)
        body = json.loads(SENT[0].data.decode())
        self.assertEqual(body["messages"][0]["content"], edited)
        self.assertEqual(body["model"], "claude-sonnet-5-6")

    def test_model_list_offers_more_than_sonnet(self):
        status, shown = self.get("/api/settings")
        self.assertEqual(status, 200)
        models = shown["ai_providers"][0]["models"]
        self.assertGreater(len(models), 1)
        self.assertIn("claude-sonnet-5-6", models)
        self.assertIn("claude-opus-5-6", models)
        status, saved = self.post("/api/settings", {"provider": "Anthropic Claude", "model": "claude-opus-5-6", "key": ""})
        self.assertEqual(status, 200)
        self.assertEqual(saved["ai_model"], "claude-opus-5-6")

    def test_reset_restores_the_default_prompt(self):
        default = data.fixtures()["prompts"]["plan"]
        self.post("/api/settings/prompt", {"id": "plan", "text": "A changed prompt."})
        status, reset = self.post("/api/settings/prompt/reset", {"id": "plan"})
        self.assertEqual(status, 200)
        self.assertEqual(reset["prompts"]["plan"], default)
        self.save_key(KEY)
        data.send_prompt("plan")
        body = json.loads(SENT[0].data.decode())
        self.assertEqual(body["messages"][0]["content"], default)

    def open_settings(self, p):
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.goto(self.base + "/settings", wait_until="domcontentloaded")
        page.wait_for_selector("#costs-save", timeout=15000)
        return browser, page

    def press(self, page, button, note, words):
        page.locator(button).click()
        page.wait_for_function("([id, words]) => document.querySelector(id).textContent === words", arg=[note, words], timeout=15000)
        for spot in (button, note):
            self.assertTrue(page.locator(spot).evaluate(
                "el => { const r = el.getBoundingClientRect(); return r.height > 0 && r.top >= 0 && r.bottom <= innerHeight; }"), spot)
        shown = [text for text in page.locator(".settings-note").all_inner_texts() if text]
        self.assertEqual(shown, [words])

    def test_each_save_shows_the_saved_message_next_to_its_button(self):
        from playwright.sync_api import sync_playwright
        saved = data.labels()["settings_saved"]
        with sync_playwright() as p:
            browser, page = self.open_settings(p)
            page.locator("#cost-freight_eur").fill("1234")
            self.press(page, "#costs-save", "#costs-note", saved)
            self.assertEqual(data.costs()["freight_eur"], 1234)
            page.locator("#cost-freight_eur").fill("1300")
            self.assertEqual(page.locator("#costs-note").inner_text(), "")
            page.locator("#ai-model").select_option("claude-opus-5-6")
            self.press(page, "#ai-save", "#ai-note", saved)
            self.assertEqual(data.settings()["ai_model"], "claude-opus-5-6")
            page.locator("#prompt-text").fill("A changed prompt.")
            self.press(page, "#prompt-save", "#prompt-note", saved)
            self.assertEqual(data.settings()["prompts"]["plan"], "A changed prompt.")
            self.press(page, "#prompt-reset", "#prompt-note", saved)
            self.assertEqual(data.settings()["prompts"]["plan"], data.fixtures()["prompts"]["plan"])
            browser.close()
        self.assertEqual(SENT, [])

    def test_failed_save_shows_the_error_and_keeps_what_was_typed(self):
        from playwright.sync_api import sync_playwright
        failed = data.labels()["settings_save_failed"]
        with sync_playwright() as p:
            browser, page = self.open_settings(p)
            page.locator("#cost-freight_eur").fill("1234")
            page.locator("#prompt-text").fill("A changed prompt.")
            for answer in ({"status": 500, "json": {}}, {"status": 200, "json": {"ok": False}}, None):
                def reply(route):
                    if route.request.method != "POST":
                        return route.continue_()
                    return route.fulfill(**answer) if answer else route.abort()
                page.route("**/api/**", reply)
                for name in ("costs-save", "ai-save", "prompt-save", "prompt-reset"):
                    with self.subTest(button=name, answer=answer):
                        page.locator(".settings-note").evaluate_all("els => els.forEach(el => { el.textContent = ''; })")
                        self.press(page, "#" + name, "#%s-note" % name.split("-")[0], failed)
                page.unroute("**/api/**")
            self.assertEqual(page.locator("#cost-freight_eur").input_value(), "1234")
            self.assertEqual(page.locator("#prompt-text").input_value(), "A changed prompt.")
            browser.close()
        self.assertFalse(os.path.exists(self.settings_path))

    def test_cost_that_is_not_a_number_is_not_called_saved(self):
        from playwright.sync_api import sync_playwright
        before = data.costs()["duty_pct"]
        with sync_playwright() as p:
            browser, page = self.open_settings(p)
            page.locator("#cost-freight_eur").fill("1234")
            page.locator("#cost-duty_pct").fill("abc")
            self.press(page, "#costs-save", "#costs-note", data.labels()["settings_saved_partly"])
            browser.close()
        self.assertEqual(data.costs()["freight_eur"], 1234)
        self.assertEqual(data.costs()["duty_pct"], before)

    def test_cost_text_is_read_as_the_right_number(self):
        for text, number in (("5,5", 5.5), ("5.5", 5.5), ("5.25", 5.25), ("0,125", 0.125), ("1,500", 1.5),
                             ("1.500", 1500), ("1.234.567", 1234567), ("1.500,25", 1500.25), ("1500,5", 1500.5),
                             ("1400", 1400), (" 19 ", 19), ("0", 0), (5.125, 5.125)):
            with self.subTest(text=text):
                status, saved = self.post("/api/costs", {"freight_eur": text})
                self.assertEqual((status, saved["freight_eur"], saved["kept"]), (200, number, []))

    def test_cost_text_that_is_not_a_number_keeps_the_old_value(self):
        self.post("/api/costs", {"freight_eur": "5,125"})
        for text in ("abc", "", "1.2.3", "1.5000", "12.34.567", "1.50,5", "1,5,5", "1,500.25", "nan", "inf", "1e3", None):
            with self.subTest(text=text):
                status, saved = self.post("/api/costs", {"freight_eur": text})
                self.assertEqual((status, saved["freight_eur"], saved["kept"]), (200, 5.125, ["freight_eur"]))

    def test_cost_left_out_of_a_save_does_not_change(self):
        self.post("/api/costs", {"freight_eur": "5,125"})
        status, saved = self.post("/api/costs", {"duty_pct": "10"})
        self.assertEqual((status, saved["freight_eur"], saved["duty_pct"], saved["kept"]), (200, 5.125, 10, []))

    def test_costs_survive_repeated_saves_in_the_form(self):
        from playwright.sync_api import sync_playwright
        saved = data.labels()["settings_saved"]
        with sync_playwright() as p:
            browser, page = self.open_settings(p)
            for typed, shown, number in (("5,5", "5,5", 5.5), ("5.5", "5,5", 5.5), ("1.500", "1.500", 1500),
                                         ("1400", "1.400", 1400), ("19", "19", 19), ("1234,125", "1.234,125", 1234.125)):
                with self.subTest(typed=typed):
                    page.locator("#cost-freight_eur").fill(typed)
                    for _ in range(3):
                        self.press(page, "#costs-save", "#costs-note", saved)
                        self.assertEqual(page.locator("#cost-freight_eur").input_value(), shown)
                        self.assertEqual(data.costs()["freight_eur"], number)
            browser.close()


if __name__ == "__main__":
    unittest.main()
