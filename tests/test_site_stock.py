"""The dealer's own cars, read from his public site once per day. The pages are trimmed copies from 30 Dec 2026."""
import json, os, unittest, unittest.mock
from io import BytesIO

import openpyxl

from report_page import WORDS, ReportPage
import data, login, site_stock

with open(os.path.join(os.path.dirname(__file__), "fixtures", "site-stock-pages.json"), encoding="utf-8") as f:
    PAGES = json.load(f)


class SiteStockTests(ReportPage):
    def setUp(self):
        super().setUp()
        self.opened = []
        for target, name, value in ((site_stock, "DELAY", 0), (site_stock, "download", self.open_page),
                                    (data, "STOCK_FILE", os.path.join(os.path.dirname(data.BASKET), "stock.json"))):
            patch = unittest.mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def open_page(self, url):
        self.opened.append(url)
        return PAGES[url]

    def folder(self):
        return os.path.join(os.path.dirname(data.STOCK_FILE), "stock_site")

    def test_both_lists_are_read_and_no_other_address(self):
        found = site_stock.read(self.open_page)
        self.assertEqual(self.opened, list(PAGES))
        self.assertEqual([(car["model"], car["year"], car["mileage"], car["price"], car["status"]) for car in found["cars"]], [
            ("FORD RANGER 2.0 EBL 170 LIMITED 1 CrewCab Pick-up", 2020, 297407, 26200, "in_stock"),
            ("MAZDA 2", 2023, 86300, 12500, "in_stock"),
            ("TOYOTA YARIS CROSS", 2025, 23500, 24500, "in_stock"),
            ("TOYOTA AQUA", 2023, 77000, 13500, "in_stock"),
            ("MAZDA CX-3", 2023, 38000, 20500, "arriving"),
            ("NISSAN NAVARA 2.3 DCI 190 4WD TEKNA", 2017, 173397, "", "arriving"),
            ("TOYOTA CHR", 2023, 46700, 22000, "arriving"),
        ])
        self.assertEqual((found["requests"], found["unread"]), (3, 0))
        self.assertEqual(found["left_out"], ["example.org", "www.instagram.com"])
        for closed in ("https://carpin.com.cy/wp-admin/", "https://carpin.com.cy/cart/", "https://example.org/product-category/cars-in-stock/",
                       "https://carpin.com.cy/product-category/cars-in-stock/?add-to-cart=1", "http://carpin.com.cy/product-category/cars-in-stock/"):
            self.assertFalse(site_stock.allowed(closed), closed)

    def test_one_read_per_day_in_the_format_of_the_excel_upload(self):
        out = data.read_site_stock()
        self.assertEqual((out["ok"], out["in_stock"], out["on_the_way"], out["file_count"]), (True, 4, 3, 7))
        again = data.read_site_stock()
        self.assertEqual((again["ok"], again["errors"][0]["key"], len(self.opened)), (False, "stock_site_today", 3))
        names = sorted(os.listdir(self.folder()))
        self.assertEqual([name[10:] for name in names], [".json", ".xlsx"])
        with open(os.path.join(self.folder(), names[1]), "rb") as f:
            copy = f.read()
        header = [cell.value for cell in openpyxl.load_workbook(BytesIO(copy)).active[1]]
        self.assertEqual(header[:-1], data.fixtures()["stock"]["template_headers"])
        import base64
        upload = data.replace_stock("copy.xlsx", base64.b64encode(copy).decode())
        self.assertEqual((upload["ok"], upload["in_stock"], upload["on_the_way"]), (True, 4, 3))

    def test_a_failed_read_keeps_the_last_copy(self):
        data.read_site_stock()
        for name in os.listdir(self.folder()):
            os.rename(os.path.join(self.folder(), name), os.path.join(self.folder(), "2026-12-01" + name[10:]))
        with unittest.mock.patch.object(site_stock, "download", side_effect=OSError("no answer")):
            out = data.read_site_stock()
        self.assertEqual((out["ok"], out["errors"][0]["key"], out["in_stock"]), (False, "stock_site_failed", 4))
        self.assertEqual(len(os.listdir(self.folder())), 2)

    def test_the_quick_score_takes_the_need_only(self):
        numbers, words = data._numbers(), data._words()
        rows = [{"model": "TOYOTA YARIS CROSS"}] * 4 + [{"model": "TOYOTA CHR"}] * 2 + [{"model": "MAZDA CX-30"}] * 4
        wanted = {"TOYOTA YARIS CROSS, HYBRID Z": 0.0, "TOYOTA YARIS, X": 1.0, "TOYOTA C-HR, S": 2 / 3, "MAZDA CX-3, XD": 1.0, "TOYOTA HARRIER, G": 1.0}
        for title, need in wanted.items():
            car = data._score_car({"title": title, "grade": "4"}, None, numbers, words, rows)
            self.assertAlmostEqual(car["need"], need, msg=title)
            self.assertEqual((car["need_unknown"], car["speed"], car["speed_unknown"], car["why"]), (False, 0.5, True, WORDS["score_why_no_sales"]))

    def test_the_stock_page_shows_the_counts_the_source_and_the_time(self):
        page = self.browse()
        page.goto(self.base + "/stock", wait_until="domcontentloaded")
        page.click("#stock-site-read")
        page.wait_for_function("(text) => document.getElementById('page').innerText.includes(text)", arg=WORDS["stock_site_today"])
        text = page.locator(".stock-site").inner_text()
        self.assertIn("4 στο στοκ, 3 στον δρόμο.", text)
        self.assertRegex(text, r"Πηγή: carpin\.com\.cy\. Διαβάστηκε \d+ \S+, .*\d\d:\d\d")
        self.assertEqual(page.locator("#stock-site-read, .sample-tag").count(), 0)
        self.assertEqual(page.locator(".stock-tile .v").all_inner_texts(), ["4", "—", "—", "—", "MAZDA 2", "—"])


if __name__ == "__main__":
    unittest.main()
