#!/usr/bin/env python3
"""LotCheck front end. Sample data, except the banzai24 login. Does not import bot.py."""
import json, os, sys, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import banzai
import data
import login

STATIC = os.path.join(HERE, "static")
PAGES = {"/", "/cars", "/ranking", "/favourites", "/bids", "/stock", "/settings", "/login", "/report", "/listing"}
OPEN_GET = {"/api/labels", "/api/login"}
OPEN_POST = {"/api/login", "/api/login/code", "/api/login/cancel"}
SIGNED_OUT = {"ok": False, "error": "signed_out"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("ui:", fmt % args)

    def send_bytes(self, body, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, obj, status=200):
        self.send_bytes(json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def send_file(self, path, content_type):
        with open(path, "rb") as f:
            self.send_bytes(f.read(), content_type)

    def signed_out(self):
        return login.saved_token() is None

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        q = urllib.parse.parse_qs(parsed.query)
        data.maybe_read_site_today()
        if path.startswith("/api/") and path not in OPEN_GET and self.signed_out():
            return self.send_json(SIGNED_OUT, 401)
        if path == "/api/labels":
            return self.send_json(data.labels())
        if path == "/api/stock-line":
            return self.send_json(data.stock_line())
        if path == "/api/stock":
            return self.send_json(data.stock())
        if path == "/api/stock-template":
            body = data.stock_template()
            self.send_response(200)
            self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            self.send_header("Content-Disposition", 'attachment; filename="stock-template.xlsx"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/cars":
            return self.send_json(data.cars_form())
        if path == "/api/ranking":
            return self.send_json(data.ranking())
        if path == "/api/plan":
            return self.send_json(data.buying_plan((q.get("budget") or [""])[0]))
        if path == "/api/costs":
            return self.send_json(data.costs())
        if path == "/api/favourites":
            return self.send_json(data.favourites())
        if path == "/api/basket":
            return self.send_json(data.basket())
        if path == "/api/bids":
            return self.send_json(data.bids_page((q.get("budget") or [""])[0]))
        if path == "/api/report":
            return self.send_json(data.report((q.get("id") or [""])[0], (q.get("url") or [""])[0]))
        if path == "/api/listing":
            return self.send_json(data.listing((q.get("url") or [""])[0]))
        if path == "/api/photo":
            url = (q.get("url") or [""])[0]
            saved = login.saved_token()
            try:
                body, content_type = data.cached_image(url, saved["token"] if saved else None)
            except Exception:
                return self.send_json({"ok": False, "error": "unreachable"}, 404)
            return self.send_bytes(body, content_type)
        if path == "/api/login":
            return self.send_json(data.login_status())
        if path == "/api/settings":
            return self.send_json(data.settings())
        if path.startswith("/static/"):
            name = os.path.basename(path)
            full = os.path.join(STATIC, name)
            if not os.path.isfile(full):
                return self.send_json({"error": "not found"}, 404)
            types = {".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8",
                     ".html": "text/html; charset=utf-8"}
            return self.send_file(full, types.get(os.path.splitext(name)[1], "application/octet-stream"))
        if path in PAGES or path.startswith("/report") or path.startswith("/listing"):
            return self.send_file(os.path.join(STATIC, "index.html"), "text/html; charset=utf-8")
        self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        origin = self.headers.get("Origin")
        if origin and urllib.parse.urlsplit(origin).netloc != self.headers.get("Host"):
            return self.send_json({"error": "other site"}, 403)
        parsed = urllib.parse.urlsplit(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode() if length else "{}"
        if parsed.path.startswith("/api/") and parsed.path not in OPEN_POST and self.signed_out():
            return self.send_json(SIGNED_OUT, 401)
        try:
            body = json.loads(raw or "{}")
        except Exception:
            return self.send_json({"error": "bad json"}, 400)
        if parsed.path == "/api/search-url":
            return self.send_json({"url": data.search_url(body)})
        if parsed.path == "/api/find":
            urls = body.get("urls")
            return self.send_json(data.find_cars(urls if urls is not None else (body.get("url") or ""), body.get("form"), body.get("searches")))
        if parsed.path == "/api/search/clear":
            return self.send_json(data.clear_search())
        if parsed.path == "/api/lot-url":
            return self.send_json(data.open_link(body.get("url") or ""))
        if parsed.path == "/api/favourites":
            return self.send_json(data.add_favourite(body.get("id") or ""))
        if parsed.path == "/api/favourites/remove":
            return self.send_json(data.remove_favourite(body.get("id") or ""))
        if parsed.path == "/api/basket":
            return self.send_json(data.add_to_basket(body.get("id") or ""))
        if parsed.path == "/api/basket/remove":
            return self.send_json(data.remove_from_basket(body.get("id") or ""))
        if parsed.path == "/api/basket/clear":
            return self.send_json(data.clear_basket())
        if parsed.path == "/api/basket/top":
            return self.send_json(data.add_basket_top(body.get("count")))
        if parsed.path == "/api/basket/favourites":
            return self.send_json(data.add_basket_favourites())
        if parsed.path == "/api/bids":
            return self.send_json(data.bids_page(body.get("budget") or ""))
        if parsed.path == "/api/bids/price":
            return self.send_json(data.set_bid_price(body.get("id") or "", body.get("sale_eur") or "", body.get("origin")))
        if parsed.path == "/api/report":
            return self.send_json(data.request_report(body.get("id") or "", body.get("url") or "", recheck=bool(body.get("recheck"))))
        if parsed.path == "/api/stock/site":
            return self.send_json(data.read_site_stock())
        if parsed.path == "/api/stock":
            return self.send_json(data.replace_stock(body.get("file_name") or "", body.get("content_b64") or ""))
        if parsed.path == "/api/login":
            return self.send_json(data.login_start(body.get("phone")))
        if parsed.path == "/api/login/code":
            return self.send_json(data.login_code(body.get("code")))
        if parsed.path == "/api/login/cancel":
            return self.send_json(data.login_cancel())
        if parsed.path == "/api/settings":
            return self.send_json(data.save_ai(body.get("provider"), body.get("model"), body.get("key")))
        if parsed.path == "/api/settings/test":
            return self.send_json(data.test_ai())
        if parsed.path == "/api/settings/logout":
            return self.send_json(data.logout())
        if parsed.path == "/api/settings/prompt":
            return self.send_json(data.save_prompt(body.get("id"), body.get("text")))
        if parsed.path == "/api/settings/prompt/reset":
            return self.send_json(data.reset_prompt(body.get("id")))
        if parsed.path == "/api/plan":
            return self.send_json(data.buying_plan(body.get("budget") or ""))
        if parsed.path == "/api/costs":
            return self.send_json(data.save_costs(body))
        self.send_json({"error": "not found"}, 404)


def main():
    host, port = "127.0.0.1", 8770
    data.SITE_READ_ON_OPEN = True
    httpd = ThreadingHTTPServer((host, port), Handler)
    print("LotCheck front end: http://%s:%d/cars" % (host, port), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
