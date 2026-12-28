"""F3. Sheet reading and written judgment. The model call is replaced by a saved answer."""
import io, json, os, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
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

CAR = json.load(open(os.path.join(pages.RECORDED, "car-answers.json"), encoding="utf-8"))
INDEX = json.load(open(os.path.join(pages.RECORDED, "history-index.json"), encoding="utf-8"))
ANSWERS = json.load(open(os.path.join(pages.RECORDED, "sheet-answers.json"), encoding="utf-8"))
SENT = []
MODE = {"sheet": "saved", "full": "saved"}


def saved_download(url, token=None):
    name = INDEX.get(url)
    if not name:
        raise AssertionError("no saved page for this address")
    return pages.load(name)


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def fake_ai(request, timeout=30):
    body = json.loads(request.data.decode())
    SENT.append(body)
    content = body["messages"][0]["content"]
    prompt = content[-1]["text"] if isinstance(content, list) else content
    if body.get("tools"):
        text = json.dumps({"outcome": "none", "fact": "", "href": "https://www.toyota.co.jp/recall-search/dc/search"}, ensure_ascii=False)
        return FakeResponse(json.dumps({"content": [{"type": "text", "text": text}]}).encode())
    kind = "sheet" if "You read one Japanese car auction sheet" in prompt else "full"
    if MODE[kind] == "broken":
        text = "this is not json"
    elif MODE[kind] == "down":
        raise OSError("offline")
    else:
        text = json.dumps(ANSWERS[kind], ensure_ascii=False)
    return FakeResponse(json.dumps({"content": [{"type": "text", "text": text}]}).encode())


class SheetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.token_path = os.path.join(cls.tmp.name, "token.json")
        cls.settings_path = os.path.join(cls.tmp.name, "settings.json")
        cls.env_path = os.path.join(cls.tmp.name, ".env")
        login.TOKEN_FILE = cls.token_path
        data.SETTINGS_FILE = cls.settings_path
        data.ENV_FILE = cls.env_path
        data.REPORTS = os.path.join(cls.tmp.name, "reports")
        cls.real_download = banzai.download
        cls.real_image = banzai.download_image
        cls.real_ai = data._ai_open
        cls.real_sleep = bot.time.sleep
        banzai.download = saved_download
        banzai.download_image = lambda url, token=None: (b"\xff\xd8\xff", "image/jpeg")
        data._ai_open = fake_ai
        cls.real_recall = data._recall_open
        data._recall_open = lambda url: "リコール等の対象はなく"
        bot.time.sleep = lambda seconds: None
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
        bot.time.sleep = cls.real_sleep
        cls.tmp.cleanup()

    def setUp(self):
        SENT.clear()
        MODE["sheet"] = "saved"
        MODE["full"] = "saved"
        data._report_jobs.clear()
        data._report_cars.clear()
        data._halt_after = None
        data.clear_saved_reports()
        with open(self.token_path, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)
        with open(self.env_path, "w", encoding="utf-8") as f:
            f.write("ANTHROPIC_API_KEY=test-key-1234\n")
        if os.path.exists(self.settings_path):
            os.remove(self.settings_path)

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=20) as r:
            return json.loads(r.read().decode())

    def post(self, path, body):
        raw = json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=raw, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())

    def wait_report(self):
        report = self.post("/api/report", {"url": CAR["url"]})
        for _ in range(80):
            if report.get("status") != "loading":
                return report
            time.sleep(0.05)
            report = self.get("/api/report?url=" + urllib.request.quote(CAR["url"], safe=""))
        self.fail("report stayed loading")

    def test_request_holds_the_image_and_a_filled_prompt(self):
        report = self.wait_report()
        self.assertEqual(report["status"], "ready")
        sheet_calls = [body for body in SENT if isinstance(body["messages"][0]["content"], list) and "You read one Japanese car auction sheet" in body["messages"][0]["content"][-1]["text"]]
        self.assertEqual(len(sheet_calls), 1)
        content = sheet_calls[0]["messages"][0]["content"]
        self.assertEqual(content[0]["type"], "image")
        self.assertTrue(content[0]["source"]["data"])
        prompt = content[-1]["text"]
        self.assertNotIn("{{", prompt)
        self.assertIn("Never guess", prompt)
        self.assertIn("Do not read out the registration plate.", prompt)
        self.assertNotIn("text_en", prompt)
        self.assertIn("{japanese, greek}", prompt)
        self.assertIn("hazards", prompt)
        self.assertIn("PROVISIONAL. Costas must correct design/GLOSSARY.md once.", prompt)
        self.assertIn("δυσανάγνωστο", prompt)
        full_calls = [body for body in SENT if isinstance(body["messages"][0]["content"], list) and "Decide. Do not summarise." in body["messages"][0]["content"][-1]["text"]]
        self.assertEqual(len(full_calls), 1)
        content = full_calls[0]["messages"][0]["content"]
        self.assertGreaterEqual(sum(1 for part in content if part.get("type") == "image"), 1)
        self.assertLessEqual(sum(1 for part in content if part.get("type") == "image"), 6)
        full = content[-1]["text"]
        self.assertNotIn("{{", full)
        self.assertIn(CAR["title"], full)
        self.assertIn("6741868", full)
        self.assertIn("PROVISIONAL. Costas must correct design/GLOSSARY.md once.", full)
        self.assertIn("Every reason and flag needs evidence from the data above.", full)
        self.assertNotIn("text_en", full)
        self.assertNotIn("sheet_en", full)

    def test_saved_answer_becomes_the_findings(self):
        report = self.wait_report()
        self.assertTrue(report["sheet_read"])
        self.assertEqual(report["sheet_findings"]["grade"], ANSWERS["sheet"]["grade_overall"])
        self.assertEqual(report["sheet_findings"]["interior_grade"], "D")
        self.assertEqual(report["sheet_findings"]["exterior_grade"], "C")
        self.assertEqual(report["chassis"], "NHP10-6741868")
        self.assertIn("FRAME_DIV=NHP10", report["recall"])
        self.assertIn("FRAME_NO=6741868", report["recall"])
        self.assertEqual(report["verdict"], "Με προσοχή")
        self.assertIsNone(report["score"])
        self.assertIsNone(report["yen"])
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/report?url=" + CAR["url"], wait_until="domcontentloaded")
            page.wait_for_selector(".sheet-fold", timeout=15000)
            page.locator(".sheet-fold").evaluate("node => node.open = true")
            text = page.locator("#page").inner_text()
            self.assertIn("Διάβασε μηχανή. Δεν έχει επαληθευτεί.", text)
            self.assertIn("NHP10-6741868", text)
            self.assertEqual(page.locator("#copy-chassis").count(), 1)
            self.assertNotIn("not repainted", text.lower())
            self.assertNotIn("Με λίγα λόγια", text)
            browser.close()

    def test_broken_answer_shows_could_not_read_the_sheet(self):
        MODE["sheet"] = "broken"
        report = self.wait_report()
        self.assertEqual(report["status"], "ready")
        self.assertFalse(report["sheet_read"])
        self.assertTrue(report["sheet_error"])
        self.assertIsNone(report["sheet_findings"])
        self.assertEqual(report["title"], CAR["title"])

    def test_model_unreachable_still_shows_the_facts(self):
        MODE["sheet"] = "down"
        MODE["full"] = "down"
        report = self.wait_report()
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["title"], CAR["title"])
        self.assertEqual(report["year"], CAR["year"])
        self.assertEqual(report["mileage"], CAR["mileage"])
        self.assertEqual(report["grade"], CAR["grade"])
        self.assertEqual(report["summary"], "")
        self.assertEqual(report["verdict"], "")
        self.assertTrue(report["sheet_error"])
        self.assertIsNone(report["score"])


if __name__ == "__main__":
    unittest.main()
