"""One live banzai24 car page, read with the saved login."""
import html, json, re, urllib.error

import banzai
import login

SITE = "https://banzai24.com/"
LOT = re.compile(r"^https://banzai24\.com/[a-z]{2}/car/[A-Z]{2}/[0-9a-f-]{36}/?$")
SHARE = re.compile(r"^https://banzai24\.com/([a-z]{2})/car/share/([0-9a-f-]{36})/?$")
PHOTO = re.compile(r"https://banzai24\.com/api/image-service/[^\"'\s]+")
FIELDS = ("year", "mileage", "color", "engine", "grade", "body number/vin", "start price", "final price", "last bid")


def lot_url_ok(url):
    return isinstance(url, str) and bool(LOT.match(url.strip()))


def link_problem(url):
    """Why a pasted link is refused: wrong_site, not_car, or empty when it is a car or share page."""
    if not isinstance(url, str) or not url.strip().startswith(SITE):
        return "wrong_site"
    return "" if lot_url_ok(url) or SHARE.match(url.strip()) else "not_car"


def _clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<!--.*?-->|<[^>]+>", " ", text or ""))).strip()


def _photos(page):
    body = re.sub(r"<(style|script)\b.*?</\1>", " ", page, flags=re.S)
    found = []
    for url in PHOTO.findall(body):
        if url not in found:
            found.append(url)
    return found


def _nuxt(page):
    found = re.search(r'<script[^>]*data-nuxt-data[^>]*>(.*?)</script>', page or "", re.S)
    if not found:
        return None
    try:
        data = json.loads(found.group(1))
    except ValueError:
        return None
    return data if isinstance(data, list) else None


def _resolve(data, value):
    if isinstance(value, int) and 0 <= value < len(data):
        return data[value]
    return value


def _sheet_and_photos(page):
    data = _nuxt(page)
    photos, sheet = [], ""
    if data:
        car = next((item for item in data if isinstance(item, dict) and "auctImage" in item and "images" in item), None)
        if car:
            sheet_url = _resolve(data, car.get("auctImage"))
            if isinstance(sheet_url, str) and sheet_url.startswith("https://banzai24.com/"):
                sheet = sheet_url
            raw = _resolve(data, car.get("images"))
            if isinstance(raw, list):
                for item in raw:
                    url = _resolve(data, item)
                    if isinstance(url, str) and url.startswith("https://banzai24.com/") and url not in photos and url != sheet:
                        photos.append(url)
    if not photos:
        photos = [url for url in _photos(page) if url != sheet]
    return photos, sheet


def _fields(page):
    body = re.sub(r"<(style|script)\b.*?</\1>", " ", page, flags=re.S)
    out = {}
    for name, value in re.findall(
            r'characteristics__name[^>]*>(.*?)</p>\s*<p[^>]*characteristics__value[^>]*>(.*?)</p>', body, re.S):
        out[_clean(name).lower()] = _clean(value)
    for name, attrs, value in re.findall(r'card-price__item-title[^>]*>(.*?)</p>\s*<h4([^>]*)>(.*?)</h4>', body, re.S):
        if "blur-content" not in attrs:
            out[_clean(name).rstrip(":").lower()] = _clean(value)
    grade = re.search(r'class="grade-badge([^"]*)"[^>]*>(.*?)</div>', body, re.S)
    if grade and "blur-content" not in grade.group(1):
        out["grade"] = _clean(grade.group(2))
    title = re.search(r'card__title-main[^>]*>(.*?)</h1>', body, re.S)
    where = re.search(r"Lot [^<]{1,80}?\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}", body)
    photos, sheet = _sheet_and_photos(page)
    return {
        "title": _clean(title.group(1)) if title else "",
        "where": _clean(where.group()) if where else "",
        "sheet": bool(sheet) or "view auction sheet" in _clean(body).lower(),
        "sheet_url": sheet,
        "fields": [{"name": key, "value": out[key]} for key in FIELDS if out.get(key)],
        "photos": photos,
        "year": out.get("year") or "",
        "mileage": out.get("mileage") or "",
        "color": out.get("color") or "",
        "grade": out.get("grade") or "",
    }


def open_link(url):
    """The car page address behind a pasted link. Only a share link needs a request.

    A share id is not a car id. The share page shows the car without a redirect, and its data names the car
    under "lot-share-<share id>". An ended share leads to a page without that entry.
    """
    problem = link_problem(url)
    if problem:
        return {"ok": False, "error": problem, "url": url}
    wanted = url.strip()
    share = SHARE.match(wanted)
    if not share:
        return {"ok": True, "error": "", "url": wanted}
    saved = login.saved_token()
    if not saved:
        return {"ok": False, "error": "signed_out", "url": url}
    try:
        page = banzai.download(wanted, saved["token"])
    except (urllib.error.URLError, TimeoutError, OSError):
        return {"ok": False, "error": "unreachable", "url": url}
    lang, share_id = share.groups()
    data = _nuxt(page) or []
    for item in data:
        lot = _resolve(data, item.get("lot-share-" + share_id)) if isinstance(item, dict) else None
        if isinstance(lot, dict):
            car = "%s%s/car/%s/%s" % (SITE, lang, _resolve(data, lot.get("countryISO")), _resolve(data, lot.get("id")))
            if lot_url_ok(car):
                return {"ok": True, "error": "", "url": car}
    return {"ok": False, "error": "removed", "url": url}


def listing(url):
    """Signed-in page for one lot."""
    wanted = (url or "").strip()
    if not lot_url_ok(wanted):
        return {"ok": False, "error": "bad_link"}
    saved = login.saved_token()
    if not saved:
        return {"ok": False, "error": "signed_out"}
    try:
        signed = _fields(banzai.download(wanted, saved["token"]))
    except (urllib.error.URLError, TimeoutError, OSError):
        return {"ok": False, "error": "unreachable"}
    if not signed.get("title"):
        return {"ok": False, "error": "removed"}
    signed.update({"ok": True, "url": wanted})
    return signed
