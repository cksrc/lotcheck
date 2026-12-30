"""Photo answers: visible damage and mismatches only. A photo result is never Καθαρό."""
import copy, unittest

from report_page import FIXTURES, NEW, WORDS, ReportPage, saved
import data
import os

CLEAN = os.path.join(FIXTURES, "report-harrier-clean.json")


class PhotoResultTests(unittest.TestCase):
    def test_the_prompt_asks_only_for_visible_damage_and_mismatches(self):
        prompt = data.fixtures()["prompts"]["full"]
        self.assertIn("Look only for visible damage and for mismatches with the sheet.", prompt)
        self.assertIn("Do not say that a panel was repainted or repaired.", prompt)
        self.assertIn("Never claim a repair or a repaint from a photo.", prompt)
        self.assertNotIn("repainted panels", prompt)

    def test_a_photo_result_never_produces_katharo(self):
        clean = data._present_photos({"photos_checked": True, "photo_mismatch": False, "photo_damage": []},
                                     [{"id": "photos", "status": "done", "colour_mismatch": False, "damage": []}], WORDS)
        self.assertEqual(clean["text"], WORDS["photos_nothing"])
        self.assertNotEqual(clean["finding_el"], WORDS["finding_clean"])
        self.assertNotIn(WORDS["finding_clean"], clean["finding_el"])
        failed = data._present_photos({"photos_checked": False}, [{"id": "photos", "status": "failed"}], WORDS)
        self.assertEqual(failed["text"], WORDS["photos_failed"])
        self.assertNotEqual(failed["finding_el"], WORDS["finding_clean"])
        shown = data._present_check({"id": "photos", "status": "done", "outcome": "none"}, WORDS)
        self.assertNotEqual(shown["finding_el"], WORDS["finding_clean"])
        self.assertEqual(shown["finding"], "")
        report = data._present_record(saved(CLEAN))
        blob = str(report["photos_check"]) + " ".join(item["text_el"] for item in report["why"])
        self.assertNotIn(WORDS["finding_clean"], report["photos_check"]["finding_el"])
        self.assertEqual(report["photos_check"]["text"], WORDS["photos_nothing"])
        self.assertNotIn(WORDS["finding_clean"], blob)

    def test_a_photo_mismatch_still_shows(self):
        rows, _ = data._why_list({"photos": [], "earlier": []}, {"photo_mismatch": True}, WORDS)
        self.assertIn(WORDS["check_photos_mismatch"], [row["text_el"] for row in rows])
        shown = data._present_photos({"photos_checked": True, "photo_mismatch": True, "photo_damage": []},
                                     [{"id": "photos", "status": "done", "colour_mismatch": True}], WORDS)
        self.assertEqual(shown["finding"], "found")
        self.assertNotEqual(shown["finding_el"], WORDS["finding_clean"])


class PhotoPageTests(ReportPage):
    def test_saved_clean_photos_say_nothing_visible_and_open_with_no_request(self):
        page = self.open_report(saved(CLEAN))
        text = page.locator("body").inner_text()
        self.assertIn(WORDS["photos_nothing"], text)
        self.assertNotIn(WORDS["finding_clean"], page.locator(".report-photos").inner_text())
        self.assertEqual(self.outside, [])

    def test_saved_photo_mismatch_still_shows_on_the_page(self):
        record = copy.deepcopy(saved(NEW))
        record["steps"]["judgment"]["data"]["photo_mismatch"] = True
        page = self.open_report(record)
        self.assertIn(WORDS["check_photos_mismatch"], page.locator("#why").inner_text())
        self.assertEqual(self.outside, [])

    def test_a_failed_photo_check_says_so(self):
        record = copy.deepcopy(saved(CLEAN))
        judgment = record["steps"]["judgment"]["data"]
        judgment["photos_checked"] = False
        for item in judgment.get("checks") or []:
            if item.get("id") == "photos":
                item["status"] = "failed"
        page = self.open_report(record)
        self.assertIn(WORDS["photos_failed"], page.locator(".report-photos").inner_text())
        self.assertEqual(self.outside, [])
