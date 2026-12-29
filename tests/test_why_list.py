"""One list of reasons. One row per fact, heaviest first, whatever the order of the model's answer."""
import copy, json, os, random, sys, tempfile, threading, time, unittest, unittest.mock
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
import banzai
import data
import login
import pages

OLD = os.path.join(ROOT, "tests", "fixtures", "report-harrier-r.json")
WORDS = json.load(open(os.path.join(ROOT, "web", "labels.json"), encoding="utf-8"))["el"]
RECALL = "https://www.toyota.co.jp/recall-search/dc/result?FRAME_DIV=MXUA80&FRAME_NO=0116678"
JAPANESE = "[%s]" % data.JAPANESE


def claim(fact, level, text, *evidence, means="Μια δοκιμαστική συνέπεια."):
    return {"fact": fact, "level": level, "text_el": text, "means_el": means, "evidence": [dict(zip(("type", "ref", "quote"), piece)) for piece in evidence]}


# Made-up claims on the saved sheet of the fixture, in the order the page must show them.
CLAIMS = [
    claim("frame", "danger", "Δοκιμή σκελετού.", ("sheet", "Αριστερή μεσαία κολόνα", "歪"), ("sheet", "Βαθμός", "R")),
    claim("history", "danger", "Δοκιμή ιστορικού.", ("history", "", "01.12.2026, 08.12.2026")),
    claim("fault", "check", "Δοκιμή λυχνίας.", ("sheet", "", "横スベリランプ点灯")),
    claim("fault", "check", "Δοκιμή προβολέων.", ("sheet", "", "ヘッドランプシステム故障表示")),
    claim("recall", "check", "Δοκιμή ανάκλησης.", ("toyota", RECALL, "Επίσημη πηγή.")),
    claim("cost", "cost", "Δοκιμή παρμπρίζ.", ("sheet", "", "FW 飛石"), ("photo", "2", "Δοκιμή φωτογραφίας.")),
    claim("good", "good", "Δοκιμή χρήσης.", ("sheet", "Χρήση", "private"), ("sheet", "Χιλιόμετρα", "19695")),
]


class WhyListTests(unittest.TestCase):
    def setUp(self):
        self.outside = []

        def blocked(name):
            def call(*args, **kwargs):
                self.outside.append(name)
                raise OSError("blocked in tests")
            return call

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for target, name, value in (
                (banzai, "download", blocked("download")), (banzai, "download_image", blocked("image")),
                (data, "_recall_open", blocked("recall")), (data, "_ai_open", blocked("ai")),
                (data, "REPORTS", os.path.join(tmp.name, "reports")), (data, "FAVOURITES", os.path.join(tmp.name, "favourites.json")),
                (data, "BASKET", os.path.join(tmp.name, "basket.json")), (data, "SETTINGS_FILE", os.path.join(tmp.name, "settings.json")),
                (login, "TOKEN_FILE", os.path.join(tmp.name, "token.json")), (app.Handler, "log_message", lambda *args: None)):
            patch = unittest.mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        with open(login.TOKEN_FILE, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)
        data._report_jobs.clear()
        os.makedirs(data.REPORTS)
        with open(OLD, encoding="utf-8") as f:
            self.record = json.load(f)

    def answer(self, items, **more):
        return {"verdict": "avoid", "verdict_reason_el": "Δοκιμή λόγου.", "story_el": "Δοκιμή ιστορίας.", "items": items, **more}

    def judged(self, items, **more):
        """The report after the judgment step alone, with a made-up answer. It counts the calls to the model."""
        record = copy.deepcopy(self.record)
        del record["steps"]["judgment"]
        data._save_record(record)
        calls = []

        def fake_ask(prompt, **kwargs):
            calls.append(prompt)
            return {"ok": True, "text": json.dumps(self.answer(items, **more), ensure_ascii=False)}

        car_id = record["lot_id"]
        data._report_jobs[car_id] = {"progress": 10, "step": "page", "result": None, "done": False}
        with unittest.mock.patch.object(data, "ask_ai", fake_ask), unittest.mock.patch.object(data, "_photo_bits", lambda row: [("", "image/jpeg")]):
            data._run_report(car_id, car_id, record["lot_url"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.outside, [])
        self.saved = data._load_record(car_id)["steps"]["judgment"]["data"]
        return data._report_jobs[car_id]["result"]

    def texts(self, report):
        return [item["text_el"] for item in report["why"]]

    def test_order_is_by_weight_whatever_the_order_of_the_model(self):
        want = [item["text_el"] for item in CLAIMS]
        self.assertEqual(self.texts(self.judged(CLAIMS)), want)
        self.assertEqual(self.texts(self.judged(CLAIMS[::-1])), want)
        for seed in range(6):
            mixed = random.Random(seed).sample(CLAIMS, len(CLAIMS))
            self.assertEqual(self.texts(self.judged(mixed)), want, seed)

    def test_fact_from_model_and_code_is_shown_once_with_the_text_of_the_model(self):
        row = {**self.record["steps"]["page"]["data"], **self.record["steps"]["sheet"]["data"], "earlier": self.record["steps"]["history"]["data"]["earlier"],
               "checks": self.record["steps"]["checks"]["data"]["checks"]}
        code = {item["fact"] for item in data._code_flags(row, row["sheet_findings"], WORDS)}
        self.assertEqual(code, {"frame", "history", "recall"})
        report = self.judged(CLAIMS)
        for fact in code:
            self.assertEqual([item["origin"] for item in report["why"] if item["fact"] == fact], ["model"], fact)

    def test_code_states_the_facts_that_the_model_left_out(self):
        report = self.judged([])
        self.assertEqual([item["fact"] for item in report["why"]], ["frame", "history", "recall"])
        frame, history, recall = report["why"]
        self.assertEqual(frame["level"], "danger")
        self.assertIn(data._fill(WORDS["history_grade_accident"], grade="R"), frame["text_el"])
        self.assertIn(data._fill(WORDS["flag_earlier_seen"], count=4, unsold=4), history["text_el"])
        self.assertEqual(recall["means_el"], "")
        self.assertEqual(recall["sources"][0]["href"], RECALL)

    def test_frame_and_recall_are_never_cut(self):
        notes = [item["japanese"] for item in self.record["steps"]["sheet"]["data"]["sheet_findings"]["notes"]]
        many = [claim("fault", "danger", "Δοκιμή βλάβης %s." % (number + 1), ("sheet", "", note)) for number, note in enumerate(notes)]
        for items in (many, many + [CLAIMS[4], CLAIMS[0]]):
            facts = [item["fact"] for item in self.judged(items)["why"]]
            self.assertGreater(len(facts), 10)
            self.assertEqual(facts[0], "frame")
            self.assertEqual(facts[-1], "recall")

    def test_unsupported_claim_is_removed_and_counted(self):
        bad = [
            claim("fault", "danger", "Χωρίς στοιχείο.", ("sheet", "", "NOT-ON-SHEET")),
            claim("cost", "cost", "Λάθος φωτογραφία.", ("photo", "99", "99")),
            claim("history", "danger", "Λάθος ημερομηνία.", ("history", "", "02.02.2020")),
            claim("frame", "danger", "Μόνο κανόνας.", ("rule", "", "Βαθμός R")),
            claim("good", "good", "Κανένα στοιχείο."),
        ]
        report = self.judged(bad + CLAIMS)
        self.assertEqual(self.texts(report), [item["text_el"] for item in CLAIMS])
        self.assertEqual(report["removed_claims"], len(bad))
        self.assertEqual(data._present_record(data._load_record(self.record["lot_id"]))["removed_claims"], len(bad))

    def test_two_claims_on_one_fact_share_a_row(self):
        second = claim("frame", "check", "Δεύτερη πρόταση.", ("sheet", "", "コアサポートXX"), means="Δεύτερη συνέπεια.")
        same_proof = claim("cost", "cost", "Η ίδια λυχνία.", ("sheet", "", "横スベリランプ点灯"))
        for items in (CLAIMS + [second, same_proof], [same_proof, second] + CLAIMS):
            report = self.judged(items)
            self.assertEqual(len(report["why"]), len(CLAIMS))
            self.assertIn("Δοκιμή σκελετού. Δεύτερη πρόταση.", self.texts(report)[0])
            self.assertEqual(report["why"][0]["level"], "danger")
            self.assertNotIn("Η ίδια λυχνία.", self.texts(report))

    def test_code_keeps_the_heavier_level(self):
        soft = [dict(CLAIMS[0], level="good")]
        self.assertEqual(self.judged(soft)["why"][0]["level"], "danger")

    def test_claim_without_a_meaning_is_a_plain_row(self):
        report = self.judged([dict(CLAIMS[2], means_el="")])
        row = next(item for item in report["why"] if item["origin"] == "model")
        self.assertEqual((row["text_el"], row["means_el"]), (CLAIMS[2]["text_el"], ""))

    def test_source_lines_are_written_from_the_saved_data(self):
        report = self.judged(CLAIMS + [claim("fault", "check", "Λάθος μέρος.", ("sheet", "Οροφή", "修正歪"))])
        lines = {item["text_el"]: [source["text"] for source in item["sources"]] for item in report["why"]}
        self.assertEqual(lines["Δοκιμή σκελετού."], ["Αριστερή μεσαία κολόνα: 歪 · Βαθμός: R"])
        self.assertEqual(lines["Δοκιμή ιστορικού."], ["01.12 και 08.12.2026 · JU Saitama · δεν πουλήθηκε"])
        self.assertEqual(lines["Δοκιμή χρήσης."], ["Χρήση: ιδιωτική · Χιλιόμετρα: 19.695 χλμ"])
        self.assertEqual(lines["Λάθος μέρος."], ["修正歪"])

    def test_whole_note_is_written_as_part_and_mark(self):
        notes = [{"note": "右Fピラー歪", "part": "δεξιά μπροστινή κολόνα", "mark": "歪", "means_el": "Στραβή."}]
        report = self.judged([claim("frame", "danger", "Δοκιμή κολόνας.", ("sheet", "", "右Fピラー歪"))], sheet_notes=notes)
        self.assertEqual(report["why"][0]["sources"][0]["text"], "Δεξιά μπροστινή κολόνα: 歪")

    def test_japanese_stays_in_the_source_lines(self):
        report = self.judged([claim("fault", "check", "Το «右FインパネXX» άλλαξε. Γράφει 横スベリ.", ("sheet", "", "右FインパネXX"))])
        for item in report["why"]:
            self.assertNotRegex(item["text_el"] + item["means_el"] + item["title_el"], JAPANESE)
        self.assertIn(WORDS["unreadable"], " ".join(self.texts(report)))
        self.assertRegex(json.dumps([item["sources"] for item in report["why"]], ensure_ascii=False), JAPANESE)

    def test_the_other_new_fields_are_saved(self):
        notes = [
            {"note": "横スベリランプ点灯", "part": "Λυχνία", "mark": "点灯", "means_el": "Ανάβει."},
            {"note": "横スベリランプ点灯", "part": "Λυχνία", "mark": "XX", "means_el": "Σημάδι που δεν είναι στη σημείωση."},
            {"note": "not a note", "part": "Λυχνία", "mark": "not", "means_el": "Δεν υπάρχει."},
        ]
        hand = [{"text_el": "Ρώτα τι μετρά ο αριθμός δίπλα στις ρόδες."}, {"text_el": "Δες το αυτοκίνητο από κοντά."}]
        self.judged(CLAIMS, sheet_notes=notes, by_hand=hand)
        self.assertEqual(self.saved["verdict_reason_el"], "Δοκιμή λόγου.")
        self.assertEqual(self.saved["story_el"], "Δοκιμή ιστορίας.")
        self.assertEqual(self.saved["sheet_notes"], [{"note": "横スベリランプ点灯", "part": "Λυχνία", "mark": "点灯", "means_el": "Ανάβει."}])
        self.assertEqual(self.saved["by_hand"], hand[:1])

    def test_verdict_reason_is_dropped_when_code_changes_the_verdict(self):
        report = self.judged(CLAIMS, verdict="buy")
        self.assertEqual(report["verdict_key"], "careful")
        self.assertEqual(self.saved["verdict_reason_el"], "")

    def test_saved_reports_draw_one_list_without_any_work(self):
        from playwright.sync_api import sync_playwright
        fixtures = [OLD] + [path for path in (os.path.join(ROOT, "tests", "fixtures", "report-harrier-r-one-list.json"),) if os.path.isfile(path)]
        self.assertEqual(len(fixtures), 2)
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:%d" % httpd.server_address[1]

        def local_only(route):
            url = route.request.url
            if url.startswith(base) and "/api/photo" not in url:
                return route.continue_()
            route.abort()

        with sync_playwright() as play:
            browser = play.chromium.launch()
            page = browser.new_page()
            page.route("**/*", local_only)
            for path in fixtures:
                with self.subTest(os.path.basename(path)):
                    with open(path, encoding="utf-8") as f:
                        text = f.read()
                    self.assertFalse(pages.holds_secret(text))
                    saved = os.path.join(data.REPORTS, self.record["lot_id"] + ".json")
                    with open(saved, "w", encoding="utf-8") as f:
                        f.write(text)
                    page.goto(base + "/report?id=" + self.record["lot_id"], wait_until="domcontentloaded")
                    page.wait_for_selector("#why")
                    self.assertEqual(page.locator(".why-list").count(), 1)
                    self.assertEqual(page.locator("h2", has_text=WORDS["why_title"]).count(), 1)
                    self.assertIn(WORDS["why_order"], page.locator("#why").inner_text())
                    self.assertNotIn("\u03a4\u03b9 \u03b1\u03bb\u03bb\u03ac\u03b6\u03b5\u03b9 \u03c4\u03b7\u03bd \u03b1\u03c0\u03cc\u03c6\u03b1\u03c3\u03b7", page.locator("body").inner_text())
                    rows = page.locator(".why-row")
                    facts = [rows.nth(number).get_attribute("data-fact") for number in range(rows.count())]
                    self.assertEqual(facts, sorted(facts, key=data.FACTS.index))
                    self.assertEqual([fact for fact in ("frame", "history", "recall") if facts.count(fact) != 1], [])
                    self.assertEqual(page.locator(".why-n").all_inner_texts(), [str(number + 1) for number in range(len(facts))])
                    levels = {WORDS["level_" + level] for level in data.LEVELS}
                    self.assertTrue(set(page.locator(".why-level").all_inner_texts()) <= levels)
                    with open(saved, encoding="utf-8") as f:
                        self.assertEqual(f.read(), text)
            browser.close()
        self.assertEqual(self.outside, [])
        self.assertEqual(data._report_jobs, {})


if __name__ == "__main__":
    unittest.main()
