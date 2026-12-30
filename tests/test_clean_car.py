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
        self.assertFalse(any(row.get("kind") == "paint" for row in why))
        self.assertNotIn(WORDS["flag_paint_none_line"], [row["text_el"] for row in why])
        damaged = data._present_record(saved(NEW))["why"][0]
        self.assertEqual((damaged["fact"], damaged["level"]), ("frame", "danger"))

    def test_why_has_no_paint_item_and_the_line_is_under_the_sheet(self):
        for path in (CLEAN, NEW):
            record = saved(path)
            report = data._present_record(record)
            self.assertFalse(any(row.get("kind") == "paint" and row["text_el"] in (WORDS["flag_paint_none_line"], WORDS["paint_sheet_line"], WORDS["flag_paint_unread"]) for row in report["why"]))
            self.assertNotIn(WORDS["flag_paint_none_line"], [row["text_el"] for row in report["why"]])
            page = self.open_report(record)
            self.assertEqual(page.locator(".paint-line").inner_text(), WORDS["paint_sheet_line"])
            order = page.evaluate("[...document.querySelectorAll('#sheet, .paint-line, #history')].map(node => node.id || node.className)")
            self.assertEqual(order[:3], ["sheet", "paint-line", "history"])
            self.assertNotIn(WORDS["flag_paint_none_line"], page.locator("#why").inner_text())
            self.assertEqual(self.outside, [])

    def test_an_older_report_drops_the_paint_row_without_editing_the_file(self):
        record = saved(CLEAN)
        path = data.REPORTS
        page = self.open_report(record)
        saved_path = os.path.join(data.REPORTS, record["lot_id"] + ".json")
        with open(saved_path, "rb") as f:
            before = f.read()
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("#print-report", timeout=20000)
        self.assertNotIn(WORDS["flag_paint_none_line"], page.locator("#why").inner_text())
        self.assertEqual(page.locator(".paint-line").inner_text(), WORDS["paint_sheet_line"])
        with open(saved_path, "rb") as f:
            self.assertEqual(f.read(), before)
        self.assertEqual(self.outside, [])
        self.assertTrue(path)

    def test_page_has_no_brace_and_no_empty_line(self):
        for path in (CLEAN, NEW):
            page = self.open_report(saved(path))
            text = page.locator("body").inner_text()
            self.assertNotRegex(text, r"[{}]|undefined|null|NaN")
            self.assertEqual([row for row in self.rows("#sheet tbody .sheet-line") + self.rows("#checks tbody tr") if not all(row[:3])], [])
            self.assertRegex(page.locator(".verdict-reason").inner_text(), r"\.$")


if __name__ == "__main__":
    unittest.main()
