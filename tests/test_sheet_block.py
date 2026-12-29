"""The auction sheet block: open, with the facts list and the table of what the sheet writes in three groups."""
import re, unittest

from report_page import NEW, OLD, WORDS, ReportPage, saved
import sheet


def note(japanese, greek="", part="", mark="", means=""):
    return {"japanese": japanese, "greek": greek}, {"note": japanese, "part": part, "mark": mark, "means_el": means}


class SheetTableTests(unittest.TestCase):
    def lines(self, findings, notes=()):
        return {group["key"]: [(row["part"], row["mark"], row["means"]) for row in group["rows"]] for group in sheet.table(findings, notes, WORDS)}

    def test_panels_with_the_same_mark_share_a_row(self):
        marks = [{"panel": "μπροστινό φτερό", "side": side, "code": "XX"} for side in ("αριστερά", "δεξιά")]
        marks += [{"panel": panel, "side": "", "code": "A1"} for panel in ("πίσω προφυλακτήρας", "μπροστινός προφυλακτήρας")]
        marks.append({"panel": "πίσω πόρτα", "side": "δεξιά", "code": "A1"})
        self.assertEqual(self.lines({"marks": marks}), {"body": [
            ("Μπροστινά φτερά, δεξί και αριστερό", "XX", "Αλλαγμένα."),
            ("Προφυλακτήρες, δεξιά πίσω πόρτα", "A1", "Μικρή γρατζουνιά.")]})

    def test_part_names_agree_in_every_language_of_the_reading(self):
        for panel, side in (("front door", "right"), ("Μπροστινή πόρτα", "δεξιά"), ("πόρτα εμπρός", "δεξιά")):
            with self.subTest(panel):
                self.assertEqual(self.lines({"marks": [{"panel": panel, "side": side, "code": "XX"}]})["body"][0], ("Δεξιά μπροστινή πόρτα", "XX", "Αλλαγμένη."))

    def test_heaviest_mark_of_a_panel_comes_first_and_one_scratch_text_is_enough(self):
        marks = [{"panel": "καπό", "side": "", "code": code} for code in ("A1", "A3", "W3")]
        self.assertEqual(self.lines({"marks": marks})["body"], [("Καπό", "W3 · A3 · A1", "Έντονο σημάδι επισκευής. Μεγάλη γρατζουνιά.")])

    def test_frame_damage_goes_to_the_frame_group_with_or_without_the_model(self):
        written, told = note("右Fピラー歪", "Δεξιά μπροστινή κολόνα: στραβή.", "δεξιά μπροστινή κολόνα", "歪", "Δοκιμή.")
        self.assertEqual(self.lines({"notes": [written]}, [told]), {"frame": [("Δεξιά μπροστινή κολόνα", "歪", "Δοκιμή.")]})
        self.assertEqual(self.lines({"notes": [written]}), {"frame": [("Δεξιά μπροστινή κολόνα", "右Fピラー歪", "στραβή.".capitalize())]})

    def test_trim_of_a_pillar_is_not_the_frame(self):
        written, _ = note("ピラー内張傷中", "Επένδυση κολόνων: φθορές.")
        self.assertEqual(self.lines({"notes": [written]}), {"other": [("Επένδυση κολόνων", "ピラー内張傷中", "Φθορές.")]})

    def test_wheel_numbers_and_grades_are_not_damage(self):
        findings = {"marks": [{"panel": "ρόδα πίσω", "side": "δεξιά", "code": "3"}], "repaint_or_repair": [{"sign": "R", "where": "βαθμός"}], "notes": [{"japanese": "R券 12550円", "greek": "Τέλος."}]}
        self.assertEqual(self.lines(findings), {})

    def test_first_registration_reads_every_saved_form(self):
        for value in ("{'year': 2024, 'month': 4, 'era_assumed': 'Reiwa (R6)'}", "2024-04 (29年)", "04/2024", "{'value': '2024-04', 'as_written': '06年04月'}", {"year": 2024, "month": 4}):
            self.assertEqual(sheet.month_year(value), "04/2024")
        self.assertEqual(sheet.month_year("unreadable"), "")


class SheetBlockTests(ReportPage):
    def test_sheet_is_open_with_facts_and_three_groups(self):
        page = self.open_report(saved(NEW))
        self.assertTrue(page.locator("#sheet").evaluate("node => node.open"))
        facts = dict(zip(page.locator(".sheet-fact dt").all_inner_texts(), page.locator(".sheet-fact dd > span").all_inner_texts()))
        self.assertEqual(list(facts), [WORDS["sheet_" + key] for key in ("chassis", "type", "first", "mileage", "grade", "colour", "use", "missing", "equipment")])
        self.assertEqual(facts[WORDS["sheet_first"]], "04/2024")
        self.assertEqual(facts[WORDS["sheet_mileage"]], "19.695")
        self.assertEqual(facts[WORDS["sheet_colour"]], "μαύρο (219)")
        self.assertEqual(page.locator(".sheet-group").all_inner_texts(), [WORDS["sheet_group_" + key] for key in ("frame", "body", "other")])
        rows = self.rows(".sheet-line")
        self.assertEqual([row[0] for row in rows[:5]], ["Δεξί μπροστινό σασί", "Δεξιά μπροστινή κολόνα", "Αριστερή μεσαία κολόνα", "Μετώπη ψυγείου", "Δεξιά μπροστά, άγνωστο κομμάτι"])
        japanese = re.compile("[%s]" % sheet.JAPANESE)
        self.assertEqual([row for row in rows if japanese.search(row[0] + row[2]) or not row[2]], [])
        order = page.evaluate("[...document.querySelectorAll('.report-card')].map(node => node.id)")
        self.assertEqual(order.index("sheet"), order.index("why") + 1)

    def test_older_report_draws_the_same_block(self):
        page = self.open_report(saved(OLD))
        self.assertEqual(page.locator(".sheet-group").count(), 3)
        self.assertIn("Δεξιά μπροστινή κολόνα", [row[0] for row in self.rows(".sheet-line")])

    def test_see_it_goes_to_the_line_and_marks_only_that(self):
        page = self.open_report(saved(NEW))
        lamp = page.locator(".why-row[data-fact=fault]", has_text="ολίσθησης")
        page.locator(".why-row[data-fact=frame] [data-see=sheet]").click()
        lamp.locator("[data-see=sheet]").click()
        marked = page.locator("#sheet .marked")
        self.assertEqual([text.split("\t")[0].strip() for text in marked.all_inner_texts()], ["Λυχνία ολίσθησης"])
        page.wait_for_function("(() => { const box = document.querySelector('#sheet .marked').getBoundingClientRect(); return box.top >= 0 && box.bottom <= innerHeight; })()")

    def test_sheet_image_opens_large(self):
        page = self.open_report(saved(NEW))
        page.locator("#sheet-open").click()
        self.assertEqual(page.locator(".photo-view").count(), 1)

    def test_unread_sheet_says_so_and_draws_no_table(self):
        record = saved(NEW)
        record["steps"]["sheet"]["data"].update(sheet_read=False, sheet_error="could not read the sheet", sheet_findings=None)
        page = self.open_report(record)
        self.assertIn(WORDS["sheet_unread"], page.locator("#sheet").inner_text())
        self.assertEqual(page.locator(".sheet-table, .sheet-facts").count(), 0)


if __name__ == "__main__":
    unittest.main()
