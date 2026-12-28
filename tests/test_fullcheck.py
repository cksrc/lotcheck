"""Full check layout, prompts, checks, and the six tests in design/FULL_CHECK.md."""
import json, os, sys, tempfile, threading, time, unittest, urllib.parse, urllib.request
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
LABELS = json.load(open(os.path.join(ROOT, "web", "labels.json"), encoding="utf-8"))
SENT = []
RECALL_MODE = {"fail": False}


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
    if body.get("tools"):
        text = json.dumps(ANSWERS["search"], ensure_ascii=False)
    elif isinstance(content, list) and "auction sheet" in content[-1]["text"]:
        text = json.dumps(ANSWERS["sheet"], ensure_ascii=False)
    else:
        text = json.dumps(ANSWERS["full"], ensure_ascii=False)
    return FakeResponse(json.dumps({"content": [{"type": "text", "text": text}]}).encode())


def fake_recall(url):
    if RECALL_MODE["fail"]:
        raise OSError("offline")
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    chassis = (query.get("FRAME_DIV") or [""])[0] + "-" + (query.get("FRAME_NO") or [""])[0]
    return "入力された車台番号 【%s】 リコール等の対象はなく" % chassis


class FullCheckTests(unittest.TestCase):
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
        cls.real_recall = data._recall_open
        cls.real_sleep = bot.time.sleep
        banzai.download = saved_download
        banzai.download_image = lambda url, token=None: (b"\xff\xd8\xff", "image/jpeg")
        data._ai_open = fake_ai
        data._recall_open = fake_recall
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
        RECALL_MODE["fail"] = False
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
        with urllib.request.urlopen(self.base + path, timeout=30) as r:
            return json.loads(r.read().decode())

    def post(self, path, body):
        raw = json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=raw, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())

    def wait_report(self):
        report = self.post("/api/report", {"url": CAR["url"]})
        for _ in range(120):
            if report.get("status") != "loading":
                return report
            time.sleep(0.05)
            report = self.get("/api/report?url=" + urllib.request.quote(CAR["url"], safe=""))
        self.fail("report stayed loading")

    def page_text(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/report?url=" + CAR["url"], wait_until="domcontentloaded")
            page.wait_for_selector("h1", timeout=20000)
            text = page.locator("#page").inner_text()
            browser.close()
        return text

    def test_repeated_fact_is_shown_once(self):
        self.wait_report()
        text = self.page_text()
        self.assertEqual(text.count("Το εσωτερικό είναι βαθμού D."), 1)

    def test_price_in_the_model_answer_is_not_shown(self):
        report = self.wait_report()
        blob = json.dumps(report, ensure_ascii=False)
        self.assertNotIn("530000", blob)
        self.assertNotIn("JP¥", blob)
        text = self.page_text()
        self.assertNotIn("530000", text)
        self.assertNotIn("JP¥", text)

    def test_failed_recall_shows_failed_with_the_link(self):
        RECALL_MODE["fail"] = True
        report = self.wait_report()
        recall = next(item for item in report["checks"] if item["id"] == "maker_recall")
        self.assertEqual(recall["status"], "failed")
        self.assertIn("recall-search", recall["href"])
        text = self.page_text()
        self.assertIn("Απέτυχε", text)
        self.assertNotIn("Καμία ανοιχτή ανάκληση", text)

    def test_mileage_mismatch_flag_appears(self):
        report = self.wait_report()
        blob = json.dumps(report.get("decision_flags"), ensure_ascii=False)
        self.assertIn("149000", blob)
        self.assertIn(CAR["mileage"], blob)
        text = self.page_text()
        self.assertIn("149000", text)
        self.assertIn(CAR["mileage"].replace(" km", ""), text)
        self.assertIn("χλμ", text)
        self.assertNotIn(" km", text)

    def test_greek_page_has_no_english_label(self):
        report = self.wait_report()
        self.assertEqual(report["status"], "ready")
        text = self.page_text()
        english = []
        for key, value in LABELS["en"].items():
            greek = LABELS["el"].get(key) or ""
            if value and value != greek and value in text and greek not in text:
                english.append(key)
        self.assertEqual(english, [])
        self.assertNotIn("read by machine", text)
        self.assertNotIn("could not read the sheet", text)
        self.assertIn(LABELS["el"]["why_title"], text)
        self.assertIn(LABELS["el"]["checks_title"], text)

    def test_plate_from_the_saved_sheet_appears_nowhere(self):
        report = self.wait_report()
        blob = json.dumps(report, ensure_ascii=False)
        plate = ANSWERS["sheet"]["registration_plate"]
        self.assertNotIn(plate, blob)
        self.assertNotIn(plate, self.page_text())
        for body in SENT:
            self.assertNotIn(plate, json.dumps(body, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
