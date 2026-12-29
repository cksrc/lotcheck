"""The header formats, and the sentences that code writes: one full sentence per fact and no fixed meaning line."""
import re, unittest

from report_page import NEW, OLD, WORDS, ReportPage, saved
import data


class HeaderTests(unittest.TestCase):
    def test_title_in_normal_letters(self):
        cases = {
            "TOYOTA HARRIER, Z LEATHER PACKAGE": "Toyota Harrier Z Leather Package",
            "TOYOTA HARRIER, PHEV Z 4WD": "Toyota Harrier PHEV Z 4WD",
            "TOYOTA HARRIER \u30cf\u30ea\u30a2\u30fc \u30d7\u30ec\u30df\u30a2\u30e0 (Harrier Premium)": "Toyota Harrier Premium",
            "TOYOTA HARRIER, ELEGANCE G AND S": "Toyota Harrier Elegance G and S",
            "BMW X1, XDRIVE 18D": "BMW X1 Xdrive 18D",
        }
        for raw, shown in cases.items():
            with self.subTest(raw):
                self.assertEqual(data._heading(raw), shown)

    def test_facts_have_one_format(self):
        page = {"year": "2024.04", "mileage": "19 695 km", "color": "Black", "grade": "R", "auction": "JU Saitama"}
        self.assertEqual(data._fact_line(page), "04/2024 · 19.695 χλμ · μαύρο · βαθμός R · JU Saitama")

    def test_the_sheet_fills_the_line_only_when_it_agrees(self):
        page = {"year": "2017", "mileage": "49 000 km"}
        self.assertEqual(data._fact_line({**page, "sheet_findings": {"first_registration": "2017-03", "mileage_km": "48132"}}), "03/2017 · 48.132 χλμ")
        self.assertEqual(data._fact_line({**page, "sheet_findings": {"first_registration": "2015-03", "mileage_km": "148132"}}), "2017 · 49.000 χλμ")


class SentenceTests(unittest.TestCase):
    ROW = {"grade": "4", "mileage": "49 000 km", "vin": "ZSU60", "chassis_mismatch": True, "photos": ["https://banzai24.com/%d.jpg" % n for n in (1, 2)],
           "earlier": [{"date": "0%d.12.2026" % day, "house": "JU Saitama", "sold": day == 1} for day in range(1, 5)]}
    SHEET = {"grade": "4.5", "mileage_km": 149000, "use_history": "rental", "repaint_or_repair": [{"sign": "W2", "where": "hood"}, {"sign": "XX", "where": "right front door"}],
             "hazards": [{"sign": "\u51a0\u6c34", "where": "floor"}]}

    def flags(self, **sheet):
        findings = {**self.SHEET, **sheet}
        return data._code_flags({**self.ROW, "sheet_findings": findings}, findings, WORDS)

    def test_code_writes_no_meaning_line(self):
        rows = self.flags()
        self.assertGreaterEqual({row["kind"] for row in rows}, {"paint", "grade_kind", "earlier", "mileage", "grade", "chassis", "hazard", "use"})
        self.assertEqual([row["means_el"] for row in rows if row["means_el"]], [])

    def test_each_kind_has_a_full_sentence(self):
        rows = {row["kind"]: row["text_el"] for row in self.flags()}
        self.assertEqual(rows["paint"], "Το φύλλο γράφει επισκευή ή αλλαγή σε 2 μέρη.")
        self.assertEqual(rows["hazard"], WORDS["hazard_flood"])
        self.assertEqual(rows["use"], WORDS["flag_use_rental"])
        self.assertEqual(rows["mileage"], "Το φύλλο γράφει 149.000 χλμ και η σελίδα 49.000 χλμ.")
        self.assertEqual(rows["earlier"], "Βγήκε 4 φορές και δεν πουλήθηκε τις 3.")
        for text in rows.values():
            self.assertRegex(text, r"[.;!]$")
            self.assertNotRegex(text, r"[{}]|: [^:]*\.? [^:]*: ")

    def test_photo_damage_keeps_its_place_in_the_source_line(self):
        row = data._photo_claims({**self.ROW, "sheet_findings": self.SHEET}, {"photo_damage": [{"what": "βαθούλωμα", "where": "πίσω πόρτα", "photo": "2"}]}, WORDS, set())[0]
        self.assertEqual(row["text_el"], WORDS["flag_photos_damage"])
        self.assertEqual([(item["photo"], item["text"]) for item in row["sources"]], [(2, "βαθούλωμα, πίσω πόρτα")])


class PageTests(ReportPage):
    def test_header_of_a_new_and_an_older_report(self):
        for path in (NEW, OLD):
            page = self.open_report(saved(path))
            self.assertEqual(page.locator("h1").inner_text(), "Toyota Harrier Z Leather Package")
            self.assertEqual(page.locator("h1 + p").inner_text(), "04/2024 · 19.695 χλμ · μαύρο · βαθμός R · εξωτερικό C · εσωτερικό B · JU Saitama")


if __name__ == "__main__":
    unittest.main()
