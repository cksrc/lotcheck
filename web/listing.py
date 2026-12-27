"""One live banzai24 car page, read with the saved login."""
import html, re, urllib.error, urllib.parse, urllib.request

import login

LOT = re.compile(r"^https://banzai24\.com/[a-z]{2}/car/[A-Z]{2}/[0-9a-f-]{36}/?$")
PHOTO = re.compile(r"https://banzai24\.com/api/image-service/[^\"'\s]+")
FIELDS = ("year", "mileage", "color", "engine", "grade", "body number/vin", "start price", "final price", "last bid")


def lot_url_ok(url):
    return isinstance(url, str) and bool(LOT.match(url.strip()))


def _clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<!--.*?-->|<[^>]+>", " ", text or ""))).strip()


def _get(url, token=None):
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "text/html"}
    if token:
        headers["Cookie"] = "__uid=" + token
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def _photos(page):
    body = re.sub(r"<(style|script)\b.*?</\1>", " ", page, flags=re.S)
    found = []
    for url in PHOTO.findall(body):
        if url not in found:
            found.append(url)
    return found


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
    return {
        "title": _clean(title.group(1)) if title else "",
        "where": _clean(where.group()) if where else "",
        "sheet": "view auction sheet" in _clean(body).lower(),
        "fields": [{"name": key, "value": out[key]} for key in FIELDS if out.get(key)],
        "photos": _photos(page),
    }


def listing(url):
    """Signed-in page for one lot."""
    wanted = (url or "").strip()
    if not lot_url_ok(wanted):
        return {"ok": False, "error": "bad_link"}
    saved = login.saved_token()
    if not saved:
        return {"ok": False, "error": "signed_out"}
    try:
        signed = _fields(_get(wanted, saved["token"]))
    except (urllib.error.URLError, TimeoutError, OSError):
        return {"ok": False, "error": "unreachable"}
    signed.update({"ok": True, "url": wanted})
    return signed
