"""A car graded 4.5 with no repair on the sheet: small marks do not lead the list, and no line is empty."""
import os, unittest

from report_page import FIXTURES, NEW, WORDS, ReportPage, saved
import data

CLEAN = os.path.join(FIXTURES, "report-harrier-clean.json")


class CleanCarTests(ReportPage):
    def test_scratches_are_a_cost_and_not_frame_damage(self):
        why = data._present_record(saved(CLEAN))["why"]
        self.assertEqual(why[0]["fact"], "recall")
        marks = next(row for row in why if any("U1" in source["text"] for source in row["sources"]))
        self.assertEqual((marks["fact"], marks["level"]), ("cost", "cost"))
        self.assertEqual(next(row for row in why if row["fact"] == "frame")["text_el"], WORDS["flag_paint_none_line"])
        damaged = data._present_record(saved(NEW))["why"][0]
        self.assertEqual((damaged["fact"], damaged["level"]), ("frame", "danger"))

    def test_page_has_no_brace_and_no_empty_line(self):
        for path in (CLEAN, NEW):
            page = self.open_report(saved(path))
            text = page.locator("body").inner_text()
            self.assertNotRegex(text, r"[{}]|undefined|null|NaN")
            self.assertEqual([row for row in self.rows("#sheet tbody .sheet-line") + self.rows("#checks tbody tr") if not all(row[:3])], [])
            self.assertRegex(page.locator(".verdict-reason").inner_text(), r"\.$")


if __name__ == "__main__":
    unittest.main()
