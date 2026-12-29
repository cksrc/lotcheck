"""Outside checks: a finding column with colour only for a finding, and no rows that belong to other blocks."""
import copy, unittest

from report_page import NEW, WORDS, ReportPage, saved
import data


class FindingTests(unittest.TestCase):
    def shown(self, **check):
        return data._present_check(check, WORDS, "Toyota")

    def test_finding_follows_the_outcome_and_not_the_status(self):
        cases = {"found": ("found", WORDS["finding_found"]), "none": ("none", WORDS["finding_clean"]), "cut": ("", WORDS["finding_no_answer"]), "failed": ("", WORDS["finding_no_answer"])}
        for outcome, expected in cases.items():
            with self.subTest(outcome):
                item = self.shown(id="model_recall", status="done", outcome=outcome)
                self.assertEqual((item["finding"], item["finding_el"]), expected)

    def test_older_search_without_an_outcome_gets_no_colour(self):
        item = self.shown(id="model_recall", status="done", result_el="Κείμενο αναζήτησης.")
        self.assertEqual((item["finding"], item["finding_el"], item["result"]), ("", WORDS["finding_read"], "Κείμενο αναζήτησης."))

    def test_a_search_that_found_nothing_has_no_source_link(self):
        page = "https://example.com/last-page-of-the-search"
        self.assertEqual(self.shown(id="chassis_web", status="done", outcome="none", href=page)["href"], "")
        self.assertEqual(self.shown(id="chassis_web", status="done", outcome="found", href=page)["href"], page)
        self.assertEqual(self.shown(id="maker_recall", status="done", outcome="none", href=page)["href"], page)

    def test_a_colour_difference_in_the_photos_moves_to_the_list(self):
        rows, _ = data._why_list({"photos": [], "earlier": []}, {"photo_mismatch": True}, WORDS)
        self.assertIn(WORDS["check_photos_mismatch"], [row["text_el"] for row in rows])


class OutsideChecksTests(ReportPage):
    def test_five_rows_with_colour_only_for_a_finding(self):
        page = self.open_report(saved(NEW))
        rows = page.locator("#checks tbody tr")
        self.assertEqual(rows.evaluate_all("rows => rows.map(row => row.dataset.check)"), ["maker_recall", "model_recall", "chassis_web", "mileage", "paid_history"])
        self.assertEqual([row[2] for row in self.rows("#checks tbody tr")], [WORDS["finding_" + key] for key in ("found", "no_answer", "clean", "impossible", "impossible")])
        self.assertEqual(self.rows("#checks tbody tr")[0][0], "Ανάκληση Toyota")
        painted = "nodes => nodes.map(node => getComputedStyle(node).backgroundColor)"
        self.assertEqual(page.locator("#checks tbody span:not(.finding)").evaluate_all(painted), ["rgb(254, 243, 199)", "rgba(0, 0, 0, 0)", "rgb(220, 252, 231)", "rgba(0, 0, 0, 0)", "rgba(0, 0, 0, 0)"])
        self.assertIn(WORDS["checks_note"], page.locator("#checks").inner_text())

    def test_photo_and_auction_rows_of_older_files_stay_off(self):
        record = copy.deepcopy(saved(NEW))
        record["steps"]["judgment"]["data"]["checks"].append({"id": "similar", "status": "done", "sold_count": 9, "low": 1, "high": 2})
        page = self.open_report(record)
        self.assertEqual(page.locator("[data-check=photos], [data-check=earlier], [data-check=similar]").count(), 0)


if __name__ == "__main__":
    unittest.main()
