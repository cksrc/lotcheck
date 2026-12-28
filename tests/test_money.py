"""Cyprus cost and highest bid from a typed sale price. No Bazaraki."""
import json, os, sys, tempfile, threading, time, unittest, urllib.request
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
import banzai
import data
import login
import pages
import search

ANSWERS = json.load(open(os.path.join(pages.RECORDED, "search-answers.json"), encoding="utf-8"))
INDEX = json.load(open(os.path.join(pages.RECORDED, "search-index.json"), encoding="utf-8"))


def saved_download(url, token=None):
    name = INDEX.get(url)
    if name:
        return pages.load(name)
    raise AssertionError("no saved page for this address")


def hand_cost(bid, costs, origin=False):
    fees = costs["auction_fee_yen"] + costs["agent_fee_yen"] + costs["inland_yen"]
    japan = (bid + fees) / costs["yen_per_eur"]
    port = japan + costs["freight_eur"] + japan * costs["insurance_pct"] / 100
    duty = 0 if origin else port * costs["duty_pct"] / 100
    vat = (port + duty) * costs["vat_pct"] / 100
    return port + duty + vat + costs["registration_eur"] + costs["preparation_eur"]


def hand_bid(sale, costs, origin=False, cut=0):
    spend = sale / (1 + costs["min_profit_pct"] / 100)
    duty = 0 if origin else costs["duty_pct"]
    port = (spend - costs["registration_eur"] - costs["preparation_eur"]) / ((1 + duty / 100) * (1 + costs["vat_pct"] / 100))
    japan = (port - costs["freight_eur"]) / (1 + costs["insurance_pct"] / 100)
    fees = costs["auction_fee_yen"] + costs["agent_fee_yen"] + costs["inland_yen"]
    bid = japan * costs["yen_per_eur"] - fees
    bid = bid * (1 - cut / 100)
    return int(round(bid))


class MoneyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        login.TOKEN_FILE = os.path.join(cls.tmp.name, "token.json")
        data.FAVOURITES = os.path.join(cls.tmp.name, "favourites.json")
        data.BASKET = os.path.join(cls.tmp.name, "basket.json")
        data.REPORTS = os.path.join(cls.tmp.name, "reports")
        data.STOCK_FILE = os.path.join(cls.tmp.name, "stock.json")
        data.SETTINGS_FILE = os.path.join(cls.tmp.name, "settings.json")
        cls.real_download = banzai.download
        banzai.download = saved_download
        search.PAUSE = 0
        app.Handler.log_message = lambda *args: None
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.costs = {
            "yen_per_eur": 165,
            "auction_fee_yen": 25000,
            "agent_fee_yen": 60000,
            "inland_yen": 20000,
            "freight_eur": 1400,
            "insurance_pct": 1,
            "duty_pct": 10,
            "vat_pct": 19,
            "registration_eur": 150,
            "preparation_eur": 300,
            "min_profit_pct": 12,
        }

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        banzai.download = cls.real_download
        cls.tmp.cleanup()

    def setUp(self):
        search._pages.clear()
        search._session.update(cars=[], found=None, incomplete=False, urls=[], form=None, searches=[])
        for path in (data.BASKET, data.STOCK_FILE, data.SETTINGS_FILE):
            if os.path.isfile(path):
                os.remove(path)
        with open(login.TOKEN_FILE, "w", encoding="utf-8") as f:
            json.dump({"raw": "", "token": "test-token", "expires_at": time.time() + 3600}, f)
        with open(data.SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"costs": self.costs}, f)

    def post(self, path, body):
        raw = json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=raw, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=20) as r:
            return json.loads(r.read().decode())

    def test_typed_sale_price_sets_cost_and_highest_bid(self):
        self.post("/api/find", {"urls": [ANSWERS["small"]["url"]]})
        car_id = self.get("/api/ranking")["cars"][0]["id"]
        self.post("/api/basket", {"id": car_id})
        page = self.post("/api/bids/price", {"id": car_id, "sale_eur": "20000", "origin": False})
        row = page["rows"][0]
        bid = hand_bid(20000, self.costs)
        self.assertEqual(row["sale_source"], "typed")
        self.assertEqual(row["bid_yen"], bid)
        self.assertAlmostEqual(row["cost_eur"], round(hand_cost(bid, self.costs), 2), places=2)
        self.assertAlmostEqual(data.cyprus_cost(bid)["cost_eur"], hand_cost(bid, self.costs), places=4)
        self.assertFalse(page["sample"])
        self.assertNotIn("bazaraki", json.dumps(page).lower())

    def test_origin_switch_drops_duty(self):
        plain = data.cyprus_cost(1000000, origin=False)["cost_eur"]
        origin = data.cyprus_cost(1000000, origin=True)["cost_eur"]
        self.assertLess(origin, plain)
        self.assertAlmostEqual(origin, hand_cost(1000000, self.costs, origin=True), places=4)

    def test_avoid_gets_no_bid(self):
        self.assertIsNone(data.highest_bid_yen(20000, verdict_key="avoid"))
        full = data.highest_bid_yen(20000, verdict_key="buy")
        careful = data.highest_bid_yen(20000, verdict_key="careful")
        self.assertEqual(careful, hand_bid(20000, self.costs, cut=10))
        self.assertLess(careful, full)
