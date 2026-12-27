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


if __name__ == "__main__":
    unittest.main()
