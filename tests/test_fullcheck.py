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
    elif isinstance(content, list) and "You read one Japanese car auction sheet" in content[-1]["text"]:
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
        self.assertEqual(recall["finding"], "")
        self.assertIn(LABELS["el"]["finding_no_answer"], text)
        self.assertNotIn("Καμία ανοιχτή ανάκληση", text)

    def test_mileage_mismatch_flag_appears(self):
        report = self.wait_report()
        blob = json.dumps(report.get("why"), ensure_ascii=False)
        pages = data._dots(data._km(CAR["mileage"]))
        self.assertIn("149.000 χλμ", blob)
        self.assertIn(pages, blob)
        text = self.page_text()
        self.assertIn("149.000 χλμ", text)
        self.assertIn(pages, text)
        self.assertIn("χλμ", text)
        self.assertNotIn(" km", text)

    def test_code_has_no_greek_letters(self):
        import re
        greek = re.compile(r"[\u0370-\u03FF\u1F00-\u1FFF]")
        for name in ("data.py", os.path.join("static", "app.js")):
            path = os.path.join(ROOT, "web", name)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            self.assertIsNone(greek.search(text), name)

    def test_header_has_no_language_switch(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/cars", wait_until="domcontentloaded")
            page.wait_for_selector("header.app", timeout=15000)
            self.assertEqual(page.locator(".lang").count(), 0)
            self.assertEqual(page.locator("[data-lang]").count(), 0)
            header = page.locator("header.app").inner_text()
            self.assertNotIn("ΕΛ", header)
            self.assertNotIn("EN", header)
            browser.close()

    def test_prompts_ask_for_greek_only(self):
        prompts = data.fixtures()["prompts"]
        blob = prompts["sheet"] + "\n" + prompts["full"]
        self.assertNotIn("text_en", blob)
        self.assertNotIn("sheet_en", blob)
        self.assertNotIn("title_en", blob)
        self.assertIn("greek", prompts["sheet"])
        self.assertIn("Greek", prompts["full"])
        self.assertIn("{{glossary}}", prompts["sheet"])
        self.assertIn("{{glossary}}", prompts["full"])
        self.assertIn("Follow the glossary exactly. Use its words. Copy the style of its good examples.", prompts["sheet"])
        self.assertIn("Follow the glossary exactly. Use its words. Copy the style of its good examples.", prompts["full"])
        self.assertIn("Every reason and flag needs evidence from the data above. Quote it. Say what the claim means for the buyer in one plain line. If you cannot point to evidence, do not make the claim.", prompts["full"])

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

    def test_report_with_photos_shows_them_and_click_opens_viewer(self):
        report = self.wait_report()
        self.assertEqual(report["status"], "ready")
        self.assertGreater(len(report.get("photos") or []), 0)
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(self.base + "/report?url=" + CAR["url"], wait_until="domcontentloaded")
            page.wait_for_selector("h1", timeout=20000)
            strip = page.locator(".report-hero + .report-photos")
            self.assertEqual(strip.count(), 1)
            text = strip.inner_text()
            self.assertIn(LABELS["el"]["photos_title"], text)
            self.assertIn(str(len(report["photos"])), text)
            self.assertIn(LABELS["el"]["photos_zoom"], text)
            thumbs = strip.locator(".photo-open")
            self.assertGreater(thumbs.count(), 0)
            self.assertLessEqual(strip.locator(".photo-open:not(.photo-more)").count(), 6)
            if len(report["photos"]) > 6:
                more = strip.locator(".photo-more")
                self.assertEqual(more.count(), 1)
                self.assertEqual(more.inner_text().strip(), "+" + str(len(report["photos"]) - 6))
            thumbs.first.click()
            page.wait_for_selector(".photo-view", timeout=10000)
            self.assertEqual(page.locator(".photo-view").count(), 1)
            self.assertEqual(page.locator(".photo-view img").count(), 1)
            browser.close()

    def test_plate_from_the_saved_sheet_appears_nowhere(self):
        report = self.wait_report()
        blob = json.dumps(report, ensure_ascii=False)
        plate = ANSWERS["sheet"]["registration_plate"]
        self.assertNotIn(plate, blob)
        self.assertNotIn(plate, self.page_text())
        for body in SENT:
            self.assertNotIn(plate, json.dumps(body, ensure_ascii=False))

    def test_claim_quoting_text_not_on_the_sheet_is_removed(self):
        saved = json.loads(json.dumps(ANSWERS))
        ANSWERS["full"]["items"] = list(ANSWERS["full"]["items"]) + [{
            "fact": "fault",
            "level": "check",
            "text_el": "Το φύλλο γράφει κάτι που δεν υπάρχει.",
            "means_el": "Αυτό δεν πρέπει να φανεί.",
            "evidence": [{"type": "sheet", "ref": "notes", "quote": "NOT-ON-SHEET-XYZ"}],
        }]
        try:
            report = self.wait_report()
        finally:
            ANSWERS.clear()
            ANSWERS.update(saved)
        blob = json.dumps(report, ensure_ascii=False)
        self.assertNotIn("NOT-ON-SHEET-XYZ", blob)
        self.assertNotIn("Το φύλλο γράφει κάτι που δεν υπάρχει.", blob)
        self.assertGreaterEqual(report.get("removed_claims") or 0, 1)
        text = self.page_text()
        count = report["removed_claims"]
        self.assertIn(data._fill(LABELS["el"]["claims_removed_one" if count == 1 else "claims_removed"], n=count), text)
        self.assertNotIn("Το φύλλο γράφει κάτι που δεν υπάρχει.", text)

    def test_claim_with_missing_photo_number_is_removed(self):
        saved = json.loads(json.dumps(ANSWERS))
        ANSWERS["full"]["items"] = list(ANSWERS["full"]["items"]) + [{
            "fact": "fault",
            "level": "check",
            "text_el": "Φαίνεται ζημιά στη φωτογραφία 99.",
            "means_el": "Αυτό δεν πρέπει να φανεί.",
            "evidence": [{"type": "photo", "ref": "99", "quote": "99"}],
        }]
        try:
            report = self.wait_report()
        finally:
            ANSWERS.clear()
            ANSWERS.update(saved)
        blob = json.dumps(report, ensure_ascii=False)
        self.assertNotIn("Φαίνεται ζημιά στη φωτογραφία 99.", blob)
        self.assertGreaterEqual(report.get("removed_claims") or 0, 1)

    def test_every_shown_claim_has_a_source_and_a_model_claim_has_a_meaning(self):
        report = self.wait_report()
        flags = report.get("why") or []
        self.assertTrue(flags)
        for item in flags:
            if item["origin"] == "model":
                self.assertTrue(item.get("means_el"), item)
            sources = item.get("sources") or []
            self.assertTrue(sources, item)
            for source in sources:
                self.assertTrue(source.get("tag"), source)
                self.assertTrue(source.get("text") or source.get("quote"), source)
        text = self.page_text()
        self.assertIn(ANSWERS["full"]["story_el"], text)
        self.assertIn("Σημαίνει:", text)
        self.assertIn("Δες το", text)
        self.assertIn("Φύλλο", text)

    def test_full_check_has_verdict_words_and_no_score_or_prices(self):
        report = self.wait_report()
        self.assertIn(report["verdict"], (LABELS["el"]["verdict_buy"], LABELS["el"]["verdict_careful"], LABELS["el"]["verdict_avoid"]))
        self.assertIsNone(report["score"])
        self.assertIsNone(report["yen"])
        self.assertIsNone(report["eur"])
        ids = [item.get("id") for item in report.get("checks") or []]
        self.assertNotIn("similar", ids)
        text = self.page_text()
        self.assertIn(report["verdict"], text)
        self.assertNotIn("¥", text)
        self.assertNotIn("€", text)
        self.assertNotIn(LABELS["el"]["col_score"], text)

    def test_model_buy_is_forced_down_for_repair_accident_or_chassis(self):
        saved = json.loads(json.dumps(ANSWERS))
        ANSWERS["full"]["verdict"] = "buy"
        try:
            report = self.wait_report()
        finally:
            ANSWERS.clear()
            ANSWERS.update(saved)
        self.assertEqual(report["grade"], "R")
        self.assertTrue(report["sheet_findings"]["repairs"] or report["sheet_findings"].get("repaint_or_repair"))
        self.assertEqual(report["verdict"], LABELS["el"]["verdict_careful"])
        self.assertEqual(report["verdict_key"], "careful")

        row = {
            "grade": "4",
            "sheet_findings": {"grade": "4", "repaint_or_repair": []},
            "chassis_mismatch": True,
        }
        self.assertEqual(data._force_verdict(row, "buy"), "careful")
        row = {
            "grade": "4",
            "sheet_findings": {"grade": "4", "repaint_or_repair": [{"sign": "W2", "where": "door"}]},
        }
        self.assertEqual(data._force_verdict(row, "buy"), "careful")
        row = {
            "grade": "R",
            "sheet_findings": {"grade": "R", "repaint_or_repair": []},
        }
        self.assertEqual(data._force_verdict(row, "buy"), "careful")
        self.assertEqual(data._force_verdict(row, "avoid"), "avoid")
        clean = {
            "grade": "4",
            "sheet_findings": {"grade": "4", "repaint_or_repair": []},
        }
        self.assertEqual(data._force_verdict(clean, "buy"), "buy")
        repair = {
            "grade": "4",
            "sheet_findings": {"grade": "4", "repaint_or_repair": [{"sign": "W2", "where": "door"}]},
        }
        self.assertEqual(data._force_verdict(repair, "buy"), "careful")

    def test_sheet_prompt_asks_for_hazards_and_report_shows_extra_rows(self):
        report = self.wait_report()
        sheet_calls = [body for body in SENT if isinstance(body["messages"][0]["content"], list) and "You read one Japanese car auction sheet" in body["messages"][0]["content"][-1]["text"]]
        prompt = sheet_calls[0]["messages"][0]["content"][-1]["text"]
        self.assertIn("hazards", prompt)
        self.assertIn("冠水", prompt)
        self.assertIn("メーター改ざん", prompt)
        ids = [item.get("id") for item in report.get("checks") or []]
        self.assertIn("paid_history", ids)
        paid = next(item for item in report["checks"] if item["id"] == "paid_history")
        self.assertEqual(paid["status"], "impossible")
        self.assertEqual(paid["result"], LABELS["el"]["check_paid_history"])
        text = self.page_text()
        self.assertIn(LABELS["el"]["check_paid_history_name"], text)
        self.assertIn(LABELS["el"]["flag_paint_found"].split("{")[0], text)

    def test_hazard_and_rental_flags_come_from_the_sheet(self):
        saved = json.loads(json.dumps(ANSWERS))
        ANSWERS["sheet"]["hazards"] = [{"sign": "冠水", "where": "floor"}]
        ANSWERS["sheet"]["use_history"] = "rental"
        try:
            report = self.wait_report()
        finally:
            ANSWERS.clear()
            ANSWERS.update(saved)
        blob = json.dumps(report.get("why"), ensure_ascii=False)
        self.assertIn("冠水", blob)
        self.assertIn(LABELS["el"]["flag_use_rental"], blob)
        hazard = next(item for item in report["why"] if item["fact"] == "hazard")
        self.assertIn(LABELS["el"]["hazard_flood"], hazard["text_el"])
        self.assertNotIn("冠水", hazard["text_el"])
        text = self.page_text()
        self.assertIn("冠水", text)
        self.assertIn(LABELS["el"]["flag_use_rental"], text)

    def test_clean_sheet_says_grade_does_not_cover_paint(self):
        import data
        row = {"grade": "4", "earlier": [], "checks": []}
        findings = {"grade": "4", "model_type": "DBA-ZSU60W", "repaint_or_repair": [], "repairs": []}
        flags = data._code_flag_data(row, findings)
        paint = next(item for item in flags if item.get("kind") == "paint")
        shown = data._present_code_flag(paint, LABELS["el"], "el", [], {**row, "sheet_findings": findings})
        self.assertIsNotNone(shown)
        self.assertEqual(shown["text_el"], LABELS["el"]["flag_paint_none_line"])
        why = data._why_list({**row, "sheet_findings": findings}, {}, LABELS["el"])[0]
        self.assertFalse(any(item.get("kind") == "paint" for item in why))
        self.assertNotIn(LABELS["el"]["flag_paint_none_line"], [item["text_el"] for item in why])

    def test_saved_greek_report_has_no_never_word(self):
        report = self.wait_report()
        self.assertEqual(report["status"], "ready")
        never = []
        with open(os.path.join(ROOT, "design", "GLOSSARY.md"), encoding="utf-8") as f:
            for line in f:
                if not line.startswith("|") or line.startswith("| Meaning") or line.startswith("|---"):
                    continue
                cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
                if len(cells) >= 3 and cells[2]:
                    never.append(cells[2])
        self.assertTrue(never)
        blob = json.dumps(report, ensure_ascii=False) + "\n" + self.page_text()
        hits = [word for word in never if word in blob]
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
