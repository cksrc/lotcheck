"""The dealer's own cars as his public site lists them. One read per day, two lists, nothing outside the site."""
import difflib, html, re, time, urllib.error, urllib.parse, urllib.request

HOST = "carpin.com.cy"
LISTS = (("in_stock", "https://carpin.com.cy/product-category/cars-in-stock/"),
         ("arriving", "https://carpin.com.cy/product-category/arriving-cars/"))
AGENT = "LotCheck stock reader (one read per day, for the dealer)"
DELAY = 3
LIMIT = 40
KM_PER_MILE = 1.609344


class SiteError(Exception):
    pass


def allowed(url):
    """Only the pages of the two lists. Admin, cart, upload and every other domain stay closed."""
    parts = urllib.parse.urlsplit(url)
    return parts.scheme == "https" and parts.netloc == HOST and not parts.query and any(
        re.fullmatch(re.escape(urllib.parse.urlsplit(start).path) + r"(page/\d+/)?", parts.path) for _, start in LISTS)


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise SiteError("the page led to another address")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.build_opener(_Stay).open(request, timeout=30) as answer:
        return answer.read().decode("utf-8", "replace")


def _text(raw):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", raw))).strip()


def _km(text):
    digits = re.sub(r"[^\d]", "", text)
    if not digits:
        return ""
    return round(int(digits) * KM_PER_MILE) if "mile" in text.lower() else int(digits)


def _card(card, status):
    """One car of a list. The site writes eight facts in a fixed order under the title."""
    facts = [_text(item) for item in re.findall(r'icon-list-text">(.*?)</span>', card, re.S)]
    title = re.search(r'heading-title[^>]*>(.*?)</h', card, re.S)
    link = re.search(r'href="(https://carpin\.com\.cy/product/[^"/]+/)"', card)
    if len(facts) != 8 or not title or not link:
        return None
    year = re.search(r"\b(?:19|20)\d\d\b", facts[0])
    model = re.sub(r"\s+", " ", re.sub(r"\b(?:19|20)\d\d\b", "", _text(title.group(1)))).strip()
    # A title can hold a typing error in the make (TOYOYA). The make field can be wrong too, so it only settles a near match.
    make = re.search(r"product_brand-([\w-]+)", card)
    first, _, rest = model.partition(" ")
    if make and 0.8 < difflib.SequenceMatcher(None, first.lower(), make.group(1)).ratio() < 1:
        model = make.group(1).upper() + " " + rest
    price = re.search(r'currencySymbol">[^<]*</span>([\d.,]+)', card)
    return {
        "model": model, "year": int(year.group()) if year else "", "mileage": _km(facts[7]), "colour": facts[1],
        "fuel": facts[4], "gearbox": facts[2], "price": round(float(price.group(1).replace(",", ""))) if price else "",
        "status": status, "url": link.group(1),
    }


def read(open_page=None):
    """Every car of both lists: {cars, requests, unread, left_out}. left_out holds the other sites the pages link to."""
    open_page = open_page or download
    cars, seen, left_out, requests, unread = [], set(), set(), 0, 0
    for status, url in LISTS:
        while url:
            if requests >= LIMIT:
                raise SiteError("the request limit was reached")
            if requests:
                time.sleep(DELAY)
            requests += 1
            body = open_page(url)
            cards = re.split(r'data-elementor-type="loop-item"', body.partition("<footer")[0])[1:]
            if not cards:
                raise SiteError("the list has no cars")
            for card in cards:
                car = _card(card, status)
                if not car:
                    unread += 1
                elif car["url"] not in seen:
                    seen.add(car["url"])
                    cars.append(car)
            for link in re.findall(r'<a\b[^>]*\bhref="(https?://[^"]+)"', body):
                host = urllib.parse.urlsplit(html.unescape(link)).netloc
                if host != HOST:
                    left_out.add(host)
            following = re.search(r'data-next-page="([^"]+)"', body)
            following = html.unescape(following.group(1)) if following else ""
            page = re.search(r'data-page="(\d+)" data-max-page="(\d+)"', body)
            more = page and int(page.group(1)) < int(page.group(2))
            url = following if more and following != url and allowed(following) else ""
    return {"cars": cars, "requests": requests, "unread": unread, "left_out": sorted(left_out)}
