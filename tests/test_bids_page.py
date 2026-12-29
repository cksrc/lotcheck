"""The Bids page shows only what works, and a failed basket change says so."""
import json, os, unittest

from report_page import NEW, WORDS, ReportPage, saved
import data


class BidsPageTests(ReportPage):
    def test_no_analysis_button_and_no_list_of_inputs(self):
        page = self.browse()
        page.goto(self.base + "/bids", wait_until="domcontentloaded")
        page.wait_for_selector("#budget")
        page.fill("#budget", "50000")
        self.assertEqual(page.locator("#run-bids, .bids-taken").count(), 0)
        self.assertEqual(page.locator("#page button").all_inner_texts(), [])
        self.assertNotIn("Τι λήφθηκε υπόψη", page.locator("#page").inner_text())


if __name__ == "__main__":
    unittest.main()
