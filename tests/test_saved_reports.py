"""Saved reports: disk files, no repeat work, one job per car."""
import json, os, re, sys, tempfile, threading, time, unittest, urllib.parse, urllib.request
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
DOWNLOADS = []
IMAGES = []
RECALLS = []
CALLS = []
GREEK = re.compile(r"[\u0370-\u03FF\u1F00-\u1FFF]")


def saved_download(url, token=None):
    DOWNLOADS.append(url)
    name = INDEX.get(url)
    if not name:
        raise AssertionError("no saved page for this address")
    return pages.load(name)


def saved_image(url, token=None):
    IMAGES.append(url)
    if not str(url).startswith("https://banzai24.com/"):
        raise ValueError("only https://banzai24.com/ is fetched")
    return b"\xff\xd8\xff", "image/jpeg"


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
    CALLS.append(body)
    content = body["messages"][0]["content"]
    if body.get("tools"):
        text = json.dumps(ANSWERS["search"], ensure_ascii=False)
    elif isinstance(content, list) and "You read one Japanese car auction sheet" in content[-1]["text"]:
        text = json.dumps(ANSWERS["sheet"], ensure_ascii=False)
    else:
        text = json.dumps(ANSWERS["full"], ensure_ascii=False)
    return FakeResponse(json.dumps({"content": [{"type": "text", "text": text}]}).encode())


def fake_recall(url):
    RECALLS.append(url)
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    chassis = (query.get("FRAME_DIV") or [""])[0] + "-" + (query.get("FRAME_NO") or [""])[0]
    return "入力された車台番号 【%s】 リコール等の対象はなく" % chassis


def counts():
    return {
        "downloads": len(DOWNLOADS),
        "images": len(IMAGES),
        "recalls": len(RECALLS),
        "calls": len(CALLS),
        "requests": len(DOWNLOADS) + len(IMAGES) + len(RECALLS),
    }


class SavedReportTests(unittest.TestCase):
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
        banzai.download_image = saved_image
        data._ai_open = fake_ai
        data._recall_open = fake_recall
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
        DOWNLOADS.clear()
        IMAGES.clear()
        RECALLS.clear()
        CALLS.clear()
        data._report_jobs.clear()
        data._report_cars.clear()
        data._halt_after = None
        data._job_starts = 0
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

    def wait_report(self, recheck=False):
        report = self.post("/api/report", {"id": CAR["id"], "url": CAR["url"], "recheck": recheck})
        for _ in range(160):
            if report.get("status") != "loading":
                return report
            threading.Event().wait(0.05)
            report = self.get("/api/report?id=" + CAR["id"])
        self.fail("report stayed loading")

    def restart(self):
        self.stop_server()
        data._report_jobs.clear()
        data._report_cars.clear()
        self.start_server()

    def reset_counts(self):
        DOWNLOADS.clear()
        IMAGES.clear()
        RECALLS.clear()
        CALLS.clear()

    def assert_idle(self):
        now = counts()
        self.assertEqual(now["requests"], 0)
        self.assertEqual(now["calls"], 0)

    def page_text(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/report?id=" + CAR["id"], wait_until="domcontentloaded")
            page.wait_for_selector("h1", timeout=20000)
            text = page.locator("#page").inner_text()
            header = page.locator("header.app").inner_text()
            browser.close()
        return text, header

    def test_restart_opens_ready_with_no_work(self):
        report = self.wait_report()
        self.assertEqual(report["status"], "ready")
        self.assertTrue(os.path.isfile(os.path.join(data.REPORTS, CAR["id"] + ".json")))
        self.restart()
        self.reset_counts()
        opened = self.post("/api/report", {"id": CAR["id"], "url": CAR["url"]})
        self.assertEqual(opened["status"], "ready")
        self.assertEqual(opened["title"], CAR["title"])
        self.assertNotIn("lang", opened)
        self.assert_idle()
        text, header = self.page_text()
        self.assertIn("Ελέγχθηκε", text)
        self.assertIn("Ξανά έλεγχος", text)
        self.assertNotIn("ΕΛ", header)
        self.assertNotIn("EN", header)
        self.assert_idle()

    def test_saved_file_with_both_languages_shows_greek_and_makes_no_work(self):
        report = self.wait_report()
        self.assertEqual(report["status"], "ready")
        path = os.path.join(data.REPORTS, CAR["id"] + ".json")
        self.assertTrue(os.path.isfile(path))
        self.assertEqual(sorted(name for name in os.listdir(data.REPORTS) if name.endswith(".json")), [CAR["id"] + ".json"])
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        judgment = saved["steps"]["judgment"]["data"]
        for item in judgment.get("reasons") or []:
            item["text_en"] = "English reason"
        for item in judgment.get("model_flags") or []:
            item["text_en"] = "English flag"
            item["title_en"] = "English title"
        judgment["sheet_text_en"] = {"exterior": "English exterior", "interior": "English interior", "missing": "English missing", "equipment": "English equipment"}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(saved, f, ensure_ascii=False, indent=2)
            f.write("\n")
        self.reset_counts()
        opened = self.post("/api/report", {"id": CAR["id"], "url": CAR["url"]})
        self.assertEqual(opened["status"], "ready")
        self.assert_idle()
        greek_reason = ANSWERS["full"]["reasons"][0]["text_el"]
        self.assertTrue(any(greek_reason == (item.get("text") or item.get("text_el")) for item in opened.get("reasons") or []))
        self.assertNotIn("English reason", json.dumps(opened, ensure_ascii=False))
        text, header = self.page_text()
        self.assertIn(greek_reason, text)
        self.assertNotIn("English reason", text)
        self.assertNotIn("English exterior", text)
        self.assert_idle()

    def test_refresh_five_times_makes_no_work(self):
        self.assertEqual(self.wait_report()["status"], "ready")
        self.reset_counts()
        for _ in range(5):
            report = self.get("/api/report?id=" + CAR["id"])
            self.assertEqual(report["status"], "ready")
        self.assert_idle()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/report?id=" + CAR["id"], wait_until="domcontentloaded")
            page.wait_for_selector("h1", timeout=20000)
            for _ in range(5):
                page.reload(wait_until="domcontentloaded")
                page.wait_for_selector("h1", timeout=20000)
                self.assertEqual(page.locator("[data-loading-step]").count(), 0)
            browser.close()
        self.assert_idle()

    def test_recheck_runs_once(self):
        self.assertEqual(self.wait_report()["status"], "ready")
        self.reset_counts()
        report = self.wait_report(recheck=True)
        self.assertEqual(report["status"], "ready")
        first = counts()
        self.assertGreater(first["requests"], 0)
        self.assertGreater(first["calls"], 0)
        self.reset_counts()
        again = self.post("/api/report", {"id": CAR["id"], "url": CAR["url"]})
        self.assertEqual(again["status"], "ready")
        self.assert_idle()
        self.assertEqual(counts()["requests"], 0)
        self.assertEqual(first["calls"], first["calls"])

    def test_resume_after_history_does_not_repeat_page_or_history(self):
        listings = []
        histories = []
        real_listing = data.live.listing
        real_history = bot.history

        def counted_listing(url):
            listings.append(url)
            return real_listing(url)

        def counted_history(url, verify=True, on_check=None):
            histories.append(url)
            return real_history(url, verify=verify, on_check=on_check)

        data.live.listing = counted_listing
        bot.history = counted_history
        try:
            data._halt_after = "history"
            self.post("/api/report", {"id": CAR["id"], "url": CAR["url"]})
            path = os.path.join(data.REPORTS, CAR["id"] + ".json")
            saved = None
            for _ in range(160):
                if os.path.isfile(path):
                    with open(path, encoding="utf-8") as f:
                        saved = json.load(f)
                    steps = saved.get("steps") or {}
                    if (steps.get("history") or {}).get("done") and not (steps.get("sheet") or {}).get("done"):
                        break
                threading.Event().wait(0.05)
            self.assertTrue(saved and (saved.get("steps") or {}).get("history", {}).get("done"))
            self.assertFalse((saved.get("steps") or {}).get("sheet", {}).get("done"))
            self.assertEqual(len(listings), 1)
            self.assertEqual(len(histories), 1)
            self.restart()
            data._halt_after = None
            listings.clear()
            histories.clear()
            DOWNLOADS.clear()
            IMAGES.clear()
            RECALLS.clear()
            CALLS.clear()
            report = self.wait_report()
            self.assertEqual(report["status"], "ready")
            self.assertEqual(listings, [])
            self.assertEqual(histories, [])
            self.assertTrue(IMAGES or CALLS)
        finally:
            data.live.listing = real_listing
            bot.history = real_history

    def test_two_opens_share_one_job(self):
        started = []
        errors = []

        def open_car():
            try:
                started.append(self.post("/api/report", {"id": CAR["id"], "url": CAR["url"]}))
            except Exception as err:
                errors.append(err)

        threads = [threading.Thread(target=open_car) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        report = self.wait_report()
        self.assertEqual(report["status"], "ready")
        self.assertEqual(data._job_starts, 1)


if __name__ == "__main__":
    unittest.main()
