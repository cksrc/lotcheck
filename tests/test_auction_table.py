"""Earlier auctions of the car in their own table: one row per attempt, then the auction on its page."""
import datetime, unittest

from report_page import NEW, WORDS, ReportPage, saved
import data


def attempt(date, house="JU Saitama", grade="R", bid="¥500 000", start="¥300 000", sold=False):
    return {"date": date, "house": house, "grade": grade, "last_bid": bid, "start_price": start, "sold": sold, "status": "Sold" if sold else "Not Sold",
            "where": "Lot 1, %s, %s 10:00" % (house, date), "url": "https://banzai24.com/en/car/JP/" + date}


class AuctionNoteTests(unittest.TestCase):
    def table(self, *earlier, page=None, **history):
        page = page or {"grade": "R", "where": "Lot 9, JU Saitama, 29.12.2026 10:00"}
        return data._auction_table({"earlier": list(earlier), **history}, page, WORDS)

    def test_note_says_only_what_the_rows_show(self):
        same = self.table(attempt("01.12.2026"), attempt("08.12.2026"))["note"]
        self.assertEqual(same, WORDS["auction_same_both"] + " " + WORDS["auction_start_same"].replace("{price}", "¥300.000"))
        moved = self.table(attempt("01.12.2026", house="U Tokyo", start="¥400 000"), attempt("08.12.2026"))["note"]
        self.assertEqual(moved, WORDS["auction_same_grade"] + " " + WORDS["auction_start_moved"].replace("{before}", "¥400.000").replace("{after}", "¥300.000"))
        self.assertEqual(self.table(attempt("01.12.2026", house="U Tokyo", grade="4"))["note"], "")

    def test_a_bid_that_banzai24_does_not_show_is_not_a_price(self):
        rows = self.table(attempt("01.12.2026", bid=""), attempt("08.12.2026", bid="¥0", start=""))["rows"]
        self.assertEqual([row["bid"] for row in rows], [WORDS["auction_bid_start"].replace("{price}", "¥300.000"), WORDS["auction_bid_unknown"], ""])

    def test_first_time_only_when_the_history_is_complete(self):
        self.assertEqual(self.table()["note"], WORDS["history_first"])
        short = self.table(history_incomplete=True, history_missing="11.09.2026")["note"]
        self.assertNotIn(WORDS["history_first"], short)
        self.assertIn("11.09.2026", short)

    def test_the_own_row_says_today_only_on_that_day(self):
        today = datetime.date.today().strftime("%d.%m.%Y")
        self.assertEqual(self.table(page={"grade": "R", "where": "Lot 9, JU Saitama, %s 10:00" % today})["rows"][-1]["result"], WORDS["auction_today"])
        self.assertEqual(self.table(page={"grade": "R", "where": "Lot 9, JU Saitama, 01.01.2020 10:00"})["rows"][-1]["result"], WORDS["auction_this"])


class AuctionTableTests(ReportPage):
    def test_one_row_per_attempt_after_the_sheet(self):
        page = self.open_report(saved(NEW))
        rows = self.rows(".auction-row")
        self.assertEqual([row[0] for row in rows], ["01.12.2026", "08.12.2026", "15.12.2026", "22.12.2026", "29.12.2026"])
        self.assertEqual(rows[0], ["01.12.2026", "JU Saitama", "R", "¥1.794.000", WORDS["auction_unsold"], WORDS["checks_source"]])
        self.assertIn("11.09.2026", page.locator("#history .table-note").inner_text())
        order = page.evaluate("[...document.querySelectorAll('.report-card')].map(node => node.id)")
        self.assertEqual(order.index("history"), order.index("sheet") + 1)

    def test_see_it_marks_the_auctions_of_the_claim(self):
        page = self.open_report(saved(NEW))
        page.locator(".why-row[data-fact=history] [data-see=history]").click()
        self.assertEqual(page.locator("#history .marked").evaluate_all("rows => rows.map(row => row.id)"), ["auction-1", "auction-2", "auction-3", "auction-4"])


if __name__ == "__main__":
    unittest.main()
