"""Live banzai24 search. One page holds 20 lots, so a full page is split by mileage."""
import os, sys, time, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import banzai
import bot
import login

PAGE_SIZE = 20
BUDGET = 40
PAUSE = 1.5

_pages = {}
_session = {"cars": [], "found": None, "incomplete": False, "urls": [], "form": None, "searches": []}


def session():
    return dict(_session)


def remember(form, searches):
    _session["form"] = form
    _session["searches"] = list(searches or [])


def clear():
    _pages.clear()
    _session.update(cars=[], found=None, incomplete=False, urls=[], form=None, searches=[])


def _download(url):
    if url in _pages:
        return _pages[url]
    saved = login.saved_token()
    if not saved:
        raise RuntimeError("signed_out")
    page = banzai.download(url, saved["token"])
    _pages[url] = page
    return page


def fetch_all(url, budget=None):
    """Every lot of one search, and whether the request cap stopped the count."""
    if budget is None:
        budget = BUDGET
    parts = urllib.parse.urlsplit(url)
    query = dict(urllib.parse.parse_qsl(parts.query))
    found, left = {}, [budget]

    def grab(lo, hi):
        if left[0] <= 0:
            return True
        asked = dict(query)
        if lo is not None:
            asked["mileageStart"], asked["mileageEnd"] = str(lo), str(hi)
        left[0] -= 1
        page_url = urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(asked)))
        lots = bot.parse_lots(_download(page_url))
        if PAUSE:
            time.sleep(PAUSE)
        if lo is None and len(lots) >= PAGE_SIZE:
            return grab(int(query.get("mileageStart", 0)), int(query.get("mileageEnd", 400000)))
        if len(lots) >= PAGE_SIZE and hi - lo > 1000 and left[0] >= 2:
            mid = (lo + hi) // 2
            left_cut = grab(lo, mid)
            right_cut = grab(mid + 1, hi)
            return left_cut or right_cut
        for lot in lots:
            found[lot["id"]] = lot
        return len(lots) >= PAGE_SIZE

    incomplete = grab(None, None)
    return list(found.values()), bool(incomplete) or left[0] <= 0


def find(urls):
    cars, incomplete = {}, False
    for url in urls:
        lots, cut = fetch_all(url)
        incomplete = incomplete or cut
        for lot in lots:
            cars[lot["id"]] = lot
    rows = list(cars.values())
    _session.update(cars=rows, found=len(rows), incomplete=incomplete, urls=list(urls))
    return {"ok": True, "found": len(rows), "incomplete": incomplete, "urls": list(urls)}
