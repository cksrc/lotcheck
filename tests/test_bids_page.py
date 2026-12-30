"""The Bids page shows only what works, and a failed basket change says so."""
import json, os, unittest

from report_page import NEW, WORDS, ReportPage, saved
import data, login


class BidsPageTests(ReportPage):
    def test_empty_basket_asks_to_pick_cars(self):
        page = self.browse()
        page.goto(self.base + "/bids", wait_until="domcontentloaded")
        page.wait_for_selector(".empty-state", timeout=15000)
        text = page.locator("#page").inner_text()
        self.assertIn(WORDS["bids_empty"], text)
        self.assertEqual(page.locator(".empty-state a").get_attribute("href"), "/ranking")
        self.assertEqual(page.locator(".empty-state a").inner_text(), WORDS["nav_ranking"])
        self.assertEqual(page.locator("#budget, .budget-bar, .basket-card, .basket-panel").count(), 0)
        page.locator(".empty-state a").click()
        page.wait_for_selector(".ranking-page", timeout=15000)

    def test_no_analysis_button_and_no_list_of_inputs(self):
        page = self.open_saved()
        page.click("[data-basket]")
        page.wait_for_selector("[data-basket].on")
        page.goto(self.base + "/bids", wait_until="domcontentloaded")
        page.wait_for_selector("#budget")
        page.fill("#budget", "50000")
        self.assertEqual(page.locator("#run-bids, .bids-taken").count(), 0)
        self.assertGreater(page.locator(".basket-card").count(), 0)
        self.assertNotIn(WORDS["bids_empty"], page.locator("#page").inner_text())
        self.assertNotIn("Τι λήφθηκε υπόψη", page.locator("#page").inner_text())

    def open_saved(self):
        page = self.browse()
        record = saved(NEW)
        self.car = record["lot_id"]
        self.open_report(record)
        page.wait_for_selector("[data-basket]")
        return page

    def test_adding_works_after_the_server_was_restarted(self):
        page = self.open_saved()
        data._report_cars.clear()
        page.click("[data-basket]")
        page.wait_for_selector("[data-basket].on")
        self.assertEqual(page.locator("[data-basket].on").first.inner_text(), WORDS["basket_in"])
        with open(data.BASKET, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["ids"], [self.car])
        self.assertEqual(self.outside, [])

    def test_a_failed_add_shows_why(self):
        page = self.open_saved()
        real = data.BASKET
        data.BASKET = os.path.join(real, "no-folder", "basket.json")
        page.click("[data-basket]")
        page.wait_for_selector("#notice")
        self.assertEqual(page.locator("[role=alert]").inner_text(), WORDS["basket_err_write"])
        self.assertEqual(page.locator("[data-basket]").first.inner_text(), WORDS["basket_add"])
        data.BASKET = real
        data._report_cars.clear()
        data.clear_saved_reports()
        page.click("[data-basket]")
        page.wait_for_function("(text) => document.getElementById('notice').textContent === text", arg=WORDS["basket_err_unknown"])
        self.assertFalse(os.path.exists(real))
        os.remove(login.TOKEN_FILE)
        page.click("[data-basket]")
        page.wait_for_function("(text) => document.getElementById('notice').textContent === text", arg=WORDS["basket_err_signed_out"])


if __name__ == "__main__":
    unittest.main()
