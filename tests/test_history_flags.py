"""Grade and auction house changes come from the auction rows, never from a banzai24 note alone."""
import copy, json, os, shutil, sys, tempfile, unittest, unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import banzai
import bot
import data
import pages

FIXTURE = os.path.join(ROOT, "tests", "fixtures", "report-harrier-r.json")
WORDS = json.load(open(os.path.join(ROOT, "web", "labels.json"), encoding="utf-8"))["el"]
NOTES = ("grade changed between auctions, per banzai24", "auction house changed, per banzai24")
SITE_NOTES = "<p>Grade has been changed since previous auction</p><p>Auction venue has been changed since the previous auction 2</p>"


def lot(grade, house, day):
    return {"grade": grade, "where": "Lot 1, %s, %02d.12.2026 12:00" % (house, day)}


class HistoryFlagTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.outside = []

        def blocked(name):
            def call(*args, **kwargs):
                self.outside.append(name)
                raise OSError("blocked in tests")
            return call

        for target, name in ((banzai, "download"), (banzai, "download_image"), (data, "_recall_open"), (data, "_ai_open")):
            patch = unittest.mock.patch.object(target, name, blocked(name))
            patch.start()
            self.addCleanup(patch.stop)
        reports = unittest.mock.patch.object(data, "REPORTS", os.path.join(tmp.name, "reports"))
        reports.start()
        self.addCleanup(reports.stop)
        data._report_jobs.clear()
        os.makedirs(data.REPORTS)
        with open(FIXTURE, encoding="utf-8") as f:
            self.record = json.load(f)
        self.car_id = self.record["lot_id"]
        self.path = os.path.join(data.REPORTS, self.car_id + ".json")
        shutil.copyfile(FIXTURE, self.path)

    def changed(self, grade=None, house=None):
        """The saved report with another grade or house in its second auction."""
        record = copy.deepcopy(self.record)
        row = record["steps"]["history"]["data"]["earlier"][1]
        if grade is not None:
            row["grade"] = grade
        if house is not None:
            row["house"] = house
            row["where"] = row["where"].replace("JU Saitama", house)
        return record

    def paint(self, report):
        return next(item for item in report["decision_flags"] if item.get("kind") == "paint")

    def test_fixture_is_the_old_file_and_holds_no_secret(self):
        history = self.record["steps"]["history"]["data"]
        for note in NOTES:
            self.assertIn(note, history["raw_flags"])
        with open(FIXTURE, encoding="utf-8") as f:
            self.assertFalse(pages.holds_secret(f.read()))

    def test_opening_the_saved_report_drops_both_flags_without_any_work(self):
        with open(self.path, "rb") as f:
            before = f.read()
        report = data.request_report(self.car_id)
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["verdict_key"], "avoid")
        shown = json.dumps(report, ensure_ascii=False)
        self.assertNotIn(WORDS["history_grade_changed"].rstrip("."), shown)
        self.assertNotIn("\u0386\u03bb\u03bb\u03b1\u03be\u03b5 \u03bf\u03af\u03ba\u03bf", shown)
        self.assertNotIn("per banzai24", shown)
        self.assertEqual({item["type"] for item in self.paint(report)["sources"]}, {"sheet"})
        self.assertEqual(len(report["flags"]), 2)
        self.assertEqual(self.outside, [])
        self.assertEqual(data._report_jobs, {})
        with open(self.path, "rb") as f:
            self.assertEqual(f.read(), before)

    def test_real_grade_change_is_shown(self):
        report = data._present_record(self.changed(grade="4"))
        text = " ".join(report["flags"])
        self.assertIn("R \u03ba\u03b1\u03b9 4", text)
        paint = self.paint(report)
        self.assertIn(WORDS["history_grade_changed"], paint["text_el"])
        self.assertIn("history", {item["type"] for item in paint["sources"]})

    def test_real_house_change_names_both_houses(self):
        report = data._present_record(self.changed(house="TAA Kanto"))
        want = data._fill(WORDS["history_house_changed"], before="TAA Kanto", after="JU Saitama")
        self.assertIn(want, report["flags"])
        self.assertIn(want, [item["text_el"] for item in report["decision_flags"]])
        self.assertNotIn(WORDS["history_grade_changed"], self.paint(report)["text_el"])

    def test_own_grade_and_house_of_the_car_count(self):
        record = copy.deepcopy(self.record)
        record["steps"]["page"]["data"].update(grade="RA", auction="USS Tokyo", where="Lot 5, USS Tokyo, 29.12.2026 11:56")
        flags = " ".join(data._present_record(record)["flags"])
        self.assertIn("RA", flags)
        self.assertIn("USS Tokyo", flags)

    def test_empty_or_unreadable_value_is_not_a_change(self):
        for value in ("", "?", "-", "unreadable", " r "):
            report = data._present_record(self.changed(grade=value))
            self.assertEqual(len(report["flags"]), 2, value)
        for where in ("", "Lot 7, 08.12.2026 15:34", "Lot 7, ju  saitama, 08.12.2026 15:34"):
            record = self.changed()
            record["steps"]["history"]["data"]["earlier"][1]["where"] = where
            self.assertEqual(len(data._present_record(record)["flags"]), 2, where)

    def test_rules_compare_normalised_values(self):
        same = [lot("4", "JU Saitama", 1), lot("", "JU  SAITAMA", 8), lot("4.0", "JU Saitama", 15)]
        self.assertEqual(bot.change_flags(same), [])
        self.assertEqual(bot.flags_for(same[-1], same), ("low", ["offered 2 times before"]))
        moved = [lot("4", "TAA Kanto", 1), lot("3.5", "JU Saitama", 8)]
        self.assertEqual(bot.change_flags(moved), ["grade changed between auctions (4 > 3.5)", "auction house changed (TAA Kanto > JU Saitama)"])

    def test_grade_that_went_up_is_said_once(self):
        rows = [lot("3", "JU Saitama", 1), lot("4", "JU Saitama", 8)]
        self.assertEqual(bot.flags_for(rows[-1], rows)[1], ["grade went UP, was 3 on 2026-12-01", "offered 1 time before"])

    def test_new_report_stores_no_note_and_sends_none_to_the_model(self):
        history = self.record["steps"]["history"]["data"]
        page = self.record["steps"]["page"]["data"]
        car = {**bot.parse_detail(SITE_NOTES), "grade": page["grade"], "where": page["where"], "vin": page["vin"], "path": history["path"]}
        rows = [{"grade": row["grade"], "where": row["where"], "url": row["url"], "status": row["status"],
                 "start price": "1 200 000 JP\u00a5", "last bid": "1 791 000 JP\u00a5"} for row in history["earlier"]] + [car]
        del self.record["steps"]["history"]
        del self.record["steps"]["judgment"]
        data._write_json(self.path, self.record)
        prompts = []

        def fake_ask(prompt, **kwargs):
            prompts.append(prompt)
            return {"ok": True, "text": json.dumps({"verdict": "avoid"})}

        data._report_jobs[self.car_id] = {"progress": 10, "step": "page", "result": None, "done": False}
        with unittest.mock.patch.object(bot, "history", lambda *args, **kwargs: (car, rows, "")), \
                unittest.mock.patch.object(data, "ask_ai", fake_ask), \
                unittest.mock.patch.object(data, "_photo_bits", lambda row: []):
            data._run_report(self.car_id, self.car_id, self.record["lot_url"])
        self.assertEqual(len(prompts), 1)
        with open(self.path, encoding="utf-8") as f:
            saved = f.read()
        self.assertTrue(json.loads(saved)["steps"]["judgment"]["done"])
        self.assertIn("offered 4 times before", saved)
        for text in (saved, prompts[0].split("Earlier auctions of this car")[-1]):
            self.assertNotIn("per banzai24", text)
            self.assertNotIn("house changed", text)
            self.assertNotIn(WORDS["history_grade_changed"], text)
        self.assertNotIn('"joined_grade": true', saved)


if __name__ == "__main__":
    unittest.main()
