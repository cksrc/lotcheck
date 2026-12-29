"""Verdict box with one reason, the buttons at the bottom, and no fixed line about the mileage papers."""
import copy, unittest

from report_page import NEW, OLD, WORDS, ReportPage, saved
import data


class VerdictReasonTests(unittest.TestCase):
    def reason(self, record, **judgment):
        record = copy.deepcopy(record)
        record["steps"]["judgment"]["data"].update(judgment)
        report = data._present_record(record)
        return report["verdict_key"], report["verdict_reason"]

    def test_reason_comes_from_the_model(self):
        self.assertEqual(self.reason(saved(NEW)), ("avoid", saved(NEW)["steps"]["judgment"]["data"]["verdict_reason_el"]))

    def test_code_gives_the_reason_only_when_it_lowered_the_verdict(self):
        self.assertEqual(self.reason(saved(NEW), verdict_key="buy", verdict_reason_el=""), ("careful", WORDS["stop_grade"]))
        self.assertEqual(self.reason(saved(NEW), verdict_reason_el=""), ("avoid", ""))

    def test_by_hand_holds_only_what_the_model_wrote(self):
        for path in (NEW, OLD):
            record = saved(path)
            self.assertEqual(len(data._present_record(record)["by_hand"]), len(record["steps"]["judgment"]["data"]["by_hand"]))


class VerdictPageTests(ReportPage):
    def test_box_story_and_buttons(self):
        record = saved(NEW)
        judgment = record["steps"]["judgment"]["data"]
        judgment["removed_claims"] = 1
        page = self.open_report(record)
        self.assertEqual(page.locator(".report-bid").inner_text().split("\n"), [WORDS["verdict_title"], WORDS["verdict_avoid"], judgment["verdict_reason_el"]])
        self.assertEqual(page.locator(".report-story").inner_text(), judgment["story_el"])
        self.assertEqual(page.locator(".report-actions > *").all_inner_texts(), [WORDS["basket_add"], "\u2606 " + WORDS["favourites_title"], WORDS["open_banzai"], WORDS["print"]])
        self.assertEqual(page.locator("#hand > *").last.inner_text(), WORDS["claims_removed_one"])

    def test_bottom_buttons_work(self):
        page = self.open_report(saved(NEW))
        page.locator(".report-actions [data-heart]").click()
        page.wait_for_selector(".report-actions .heart.on")
        self.assertEqual(len(data.favourites()["ids"]), 1)


if __name__ == "__main__":
    unittest.main()
