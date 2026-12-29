"""The text a reader sees holds no unfilled {label} part. Every saved report shape is opened in the browser."""
import copy, glob, json, os, sys, tempfile, threading, time, unittest, unittest.mock
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
import banzai
import bot
import data
import login
import pages
import search

FIXTURE = os.path.join(ROOT, "tests", "fixtures", "report-harrier-r.json")
OWNER_REPORTS = os.path.join(ROOT, "web", "reports")
SEARCH = json.load(open(os.path.join(pages.RECORDED, "search-answers.json"), encoding="utf-8"))["many"]
INDEX = json.load(open(os.path.join(pages.RECORDED, "search-index.json"), encoding="utf-8"))
HOUSE = json.load(open(os.path.join(ROOT, "web", "labels.json"), encoding="utf-8"))["el"]["history_house_changed"]
REPAIRED = "graded R, accident repair recorded"

# The saved flags and auctions (house, grade), oldest first, the car last, and the two houses to show.
# The first four are the owner's saved reports 01a2afe3-f91a, -f8d0, -f678 and -f934.
SHAPES = {
    "f91a": ([REPAIRED, "grade changed between auctions (4 > R > R > R)", "auction house changed (JU Saitama, U Tokyo)", "offered 3 times before"],
             [("U Tokyo", "4"), ("JU Saitama", "R"), ("JU Saitama", "R"), ("JU Saitama", "R")], ("U Tokyo", "JU Saitama")),
    "f8d0": ([REPAIRED, "auction house changed (JU Saitama, TAA Kanto)", "offered 9 times before"],
             [("TAA Kanto", "R"), ("JU Saitama", "R"), ("TAA Kanto", "R")] + [("JU Saitama", "R")] * 7, ("TAA Kanto", "JU Saitama")),
    "f678": ([REPAIRED, "auction house changed (JU Saitama, U Tokyo)", "offered 2 times before"],
             [("U Tokyo", "R"), ("JU Saitama", "R"), ("JU Saitama", "R")], ("U Tokyo", "JU Saitama")),
    "f934": (["grade went UP, was 3 on 2026-11-18", "auction house changed (JU Saitama, MIRIVE Saitama, U Tokyo)", "offered 6 times before", "start price cut from 900 000 JPY to 780 000 JPY"],
             [("U Tokyo", "3.5"), ("MIRIVE Saitama", "3"), ("U Tokyo", "3.5"), ("U Tokyo", "3.5"), ("JU Saitama", "3.5"), ("JU Saitama", "3.5"), ("JU Saitama", "3.5")], ("U Tokyo", "JU Saitama")),
    "one readable house": ([REPAIRED, "auction house changed (JU Saitama, U Tokyo)", "offered 2 times before"],
                           [("", "R"), ("unreadable", "R"), ("JU Saitama", "R")], None),
    "no house": (["auction house changed, per banzai24", "grade changed between auctions, per banzai24"],
                 [("", ""), ("", ""), ("", "")], None),
    "first auction": ([], [("JU Saitama", "4")], None),
}


def saved_shape(base, car_id, flags, auctions):
    """The fixture with another car id, other saved flags and other auctions."""
    record = copy.deepcopy(base)
    steps = record["steps"]
    record["lot_id"] = steps["page"]["data"]["car_id"] = car_id
    record["lot_url"] = steps["page"]["data"]["lot_url"] = "https://banzai24.com/en/car/JP/" + car_id
    lines = ["Lot %d, %s%02d.12.2026 12:00" % (number, house + ", " if house else "", number) for number, (house, grade) in enumerate(auctions, 1)]
    house, grade = auctions[-1]
    steps["page"]["data"].update(auction=house, grade=grade, where=lines[-1])
    history = steps["history"]["data"]
    sample = history["earlier"][0]
    history["earlier"] = [dict(sample, house=house, grade=grade, where=line, date="%02d.12.2026" % number)
                          for number, ((house, grade), line) in enumerate(zip(auctions[:-1], lines), 1)]
    history.update(raw_flags=list(flags), history_incomplete=False, history_missing="", history_note="")
    judgment = steps["judgment"]["data"]
    judgment["code_flags"] = [item for item in judgment["code_flags"] if item["kind"] == "paint"] + [
        {"kind": "history", "level": "check", "flag": flag} for flag in flags if not flag.startswith("offered ")]
    return record


class PageTextTests(unittest.TestCase):
    def setUp(self):
        from playwright.sync_api import sync_playwright
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.outside = []

        def blocked(name):
            def call(*args, **kwargs):
                self.outside.append(name)
                raise OSError("blocked in tests")
            return call

        def saved_page(url, token=None):
            name = INDEX.get(url)
            return pages.load(name) if name else blocked("download")()

        place = lambda name: os.path.join(tmp.name, name)
        for target, name, value in (
                (login, "TOKEN_FILE", place("token.json")), (data, "REPORTS", place("reports")),
                (data, "FAVOURITES", place("favourites.json")), (data, "BASKET", place("basket.json")),
                (data, "STOCK_FILE", place("stock.json")), (data, "SETTINGS_FILE", place("settings.json")),
                (data, "ENV_FILE", place(".env")), (search, "PAUSE", 0),
                (banzai, "download", saved_page), (banzai, "download_image", lambda url, token=None: (b"\xff\xd8\xff", "image/jpeg")),
                (data, "_ai_open", blocked("ai")), (data, "_recall_open", blocked("recall")),
                (app.Handler, "log_message", lambda *args: None)):
            patch = unittest.mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        for box in (data._report_jobs, data._report_cars):
            box.clear()
            self.addCleanup(box.clear)
        search.clear()
        self.addCleanup(search.clear)
        os.makedirs(data.REPORTS)
        with open(login.TOKEN_FILE, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)
        with open(FIXTURE, encoding="utf-8") as f:
            self.fixture = json.load(f)

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.base = "http://127.0.0.1:%d" % httpd.server_address[1]
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        play = sync_playwright().start()
        self.addCleanup(play.stop)
        browser = play.chromium.launch()
        self.addCleanup(browser.close)
        self.page = browser.new_page()
        self.page.route("**/*", self.only_this_server)

    def only_this_server(self, route):
        url = route.request.url
        if url.startswith(self.base):
            return route.continue_()
        if not url.startswith("https://fonts.googleapis.com/"):
            self.outside.append("browser")
        route.abort()

    def save(self, record):
        with open(os.path.join(data.REPORTS, record["lot_id"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False)
        return record["lot_id"]

    def visible(self, path, ready):
        """All text on the page with every fold open. A failure names only the lines with a brace."""
        self.page.goto(self.base + path, wait_until="domcontentloaded")
        self.page.wait_for_selector(ready, timeout=20000)
        self.page.evaluate("document.querySelectorAll('details').forEach((fold) => { fold.open = true; })")
        text = self.page.locator("body").inner_text()
        self.assertEqual([line for line in text.splitlines() if "{" in line or "}" in line], [], path)
        return text

    def report_text(self, car_id):
        return self.visible("/report?id=" + car_id, "#print-report")

    def test_no_page_shows_an_unfilled_label(self):
        data.find_cars([SEARCH["url"]])
        cars = {}
        for car_id, (name, (flags, auctions, houses)) in zip(SEARCH["ids"], SHAPES.items()):
            cars[self.save(saved_shape(self.fixture, car_id, flags, auctions))] = (name, houses)
        cars[self.save(self.fixture)] = ("fixture", None)
        for path in glob.glob(os.path.join(OWNER_REPORTS, "*.json")):
            with open(path, encoding="utf-8") as f:
                record = json.load(f)
            if data._record_complete(record) and record["lot_id"] not in cars:
                history, page = (record["steps"][name]["data"] for name in ("history", "page"))
                houses = bot.house_steps(data._auction_rows(history.get("earlier"), page))
                cars[self.save(record)] = ("saved report", tuple(houses[-2:]) if len(houses) > 1 else None)

        opening = HOUSE.split("{")[0]
        for car_id, (name, houses) in cars.items():
            with self.subTest(name, car=car_id):
                text = self.report_text(car_id)
                if houses:
                    self.assertTrue(data._fill(HOUSE, before=houses[0], after=houses[1]) in text, "both houses are shown")
                else:
                    self.assertFalse(opening in text, "no house change is shown")
                data.add_favourite(car_id)
                data.add_to_basket(car_id)
        for path, ready in (("/ranking", "#bid-rows tr"), ("/favourites", ".bid-table tbody tr"), ("/bids", ".basket-card"), ("/cars", "#find")):
            with self.subTest(path):
                self.visible(path, ready)
        self.assertEqual(self.outside, [])
        self.assertEqual(data._report_jobs, {})

    def test_labels_edited_while_the_server_runs_do_not_reach_older_code(self):
        flags, auctions, houses = SHAPES["f91a"]
        car_id = self.save(saved_shape(self.fixture, SEARCH["ids"][0], flags, auctions))
        real_load = data._load

        def edited(name):
            out = real_load(name)
            if name == "labels.json":
                out["el"]["history_house_changed"] = "{old_house} / {new_house}"
            return out

        with unittest.mock.patch.object(data, "_load", edited):
            text = self.report_text(car_id)
        self.assertTrue(data._fill(HOUSE, before=houses[0], after=houses[1]) in text)

    def test_flag_the_rows_cannot_fill_has_no_sentence(self):
        words = data._words()
        for rows in ([], [{"where": "Lot 1, JU Saitama, 01.12.2026 12:00", "grade": "4"}]):
            for flag in ("auction house changed (JU Saitama, U Tokyo)", "grade changed between auctions (4 > R)"):
                self.assertEqual(data._flag_text(flag, rows), "")
                self.assertIsNone(data._present_code_flag({"kind": "history", "flag": flag}, words, "el", rows))


if __name__ == "__main__":
    unittest.main()
