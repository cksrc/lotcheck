"""One data layer for the LotCheck front end. Search, ranking, and favourites use the live session. Other screens still use sample data."""
import json, os, re, time, urllib.parse, zipfile
from io import BytesIO
from urllib.parse import quote
from xml.sax.saxutils import escape

import listing as live
import login
import search

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


def fixtures():
    return _load("fixtures.json")


def labels(lang):
    tables = _load("labels.json")
    chosen = tables.get(lang) or {}
    greek = tables.get("el") or {}
    out = dict(greek)
    out.update({k: v for k, v in chosen.items() if v})
    return out


def stock_line():
    return fixtures()["stock_line"]


STOCK_FILE = os.path.join(HERE, "stock.json")
STOCK_ENDS = (".xlsx", ".xls", ".csv")


def _stock_name():
    if not os.path.isfile(STOCK_FILE):
        return ""
    try:
        with open(STOCK_FILE, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return ""
    name = os.path.basename(str((raw or {}).get("file_name") or "")).strip()
    return name if _stock_ok(name) else ""


def _stock_ok(name):
    lower = (name or "").lower()
    return bool(name) and lower.endswith(STOCK_ENDS)


def stock():
    data = fixtures()
    row = dict(data["stock"])
    row.pop("template_headers", None)
    chosen = _stock_name()
    if chosen:
        row["file_name"] = chosen
    row["sample"] = bool(data.get("sample"))
    return row


def stock_template():
    headers = fixtures()["stock"]["template_headers"]
    cells = []
    for index, header in enumerate(headers):
        col = chr(ord("A") + index)
        cells.append(
            '<c r="%s1" t="inlineStr"><is><t>%s</t></is></c>' % (col, escape(str(header)))
        )
    sheet = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        "<sheetData><row r=\"1\">%s</row></sheetData></worksheet>" % "".join(cells)
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Stock" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        "</Relationships>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        "</Types>"
    )
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        zf.writestr("xl/worksheets/sheet1.xml", sheet)
    return buf.getvalue()


def replace_stock(file_name):
    name = os.path.basename(str(file_name or "")).strip()
    if not _stock_ok(name):
        out = stock()
        out["ok"] = False
        return out
    with open(STOCK_FILE, "w", encoding="utf-8") as f:
        json.dump({"file_name": name}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    out = stock()
    out["ok"] = True
    return out


def _blank_form():
    cars = fixtures()["cars"]
    return {
        "country": cars["country"],
        "section": cars["section"],
        "main": [{"id": row["id"], "value": [] if isinstance(row.get("value"), list) else ""} for row in cars["main"]],
        "more": [{"id": row["id"], "value": [] if isinstance(row.get("value"), list) else ""} for row in cars["more"]],
        "only_new": False,
    }


def _set_field(rows, field_id, value):
    for row in rows:
        if row["id"] == field_id:
            row["value"] = value
            return


def form_from_url(url):
    form = _blank_form()
    parts = urllib.parse.urlsplit(url or "")
    bits = [urllib.parse.unquote(bit).replace("_", " ") for bit in parts.path.split("/") if bit]
    if len(bits) >= 2:
        _set_field(form["main"], "make", bits[1])
    models = []
    if len(bits) >= 3:
        models.append(bits[2])
    query = urllib.parse.parse_qs(parts.query)
    for extra in query.get("models") or []:
        name = urllib.parse.unquote(extra).replace("_", " ")
        if name and name not in models:
            models.append(name)
    if models:
        _set_field(form["main"], "model", models)
    pairs = (
        ("main", "y1", "yearStart"),
        ("main", "y2", "yearEnd"),
        ("main", "k1", "mileageStart"),
        ("main", "k2", "mileageEnd"),
        ("more", "wheel", "steeringWheelSide"),
        ("more", "cc1", "engineCapacityStart"),
        ("more", "cc2", "engineCapacityEnd"),
        ("more", "hp1", "enginePowerStart"),
        ("more", "hp2", "enginePowerEnd"),
        ("more", "lot", "lotNumber"),
        ("more", "mod", "modelGrade"),
        ("more", "body", "modelType"),
    )
    for group, field_id, key in pairs:
        values = query.get(key) or []
        if values:
            _set_field(form[group], field_id, values[0])
    many = (
        ("gear", "transmissions"),
        ("drive", "drivetrains"),
        ("color", "color"),
        ("house", "auctions"),
        ("rating", "gradeOrigin"),
        ("status", "status"),
        ("tag", "tag"),
    )
    for field_id, key in many:
        values = [item for item in (query.get(key) or []) if item]
        if values:
            _set_field(form["more"], field_id, values)
    form["only_new"] = "4" in (query.get("tag") or [])
    if query.get("countryISO"):
        form["country"] = query["countryISO"][0]
    if query.get("source"):
        form["section"] = query["source"][0]
    return form


def _saved_form():
    saved = search.session().get("form")
    if isinstance(saved, dict) and saved.get("main"):
        return saved
    urls = search.session().get("urls") or []
    if urls:
        return form_from_url(urls[0])
    return None


def cars_form():
    cars = fixtures()["cars"]
    saved = _saved_form()
    form = saved or {
        "country": cars["country"],
        "section": cars["section"],
        "main": cars["main"],
        "more": cars["more"],
        "only_new": cars["only_new"],
    }
    searches = search.session().get("searches")
    if not isinstance(searches, list):
        searches = []
    return {
        "country": form.get("country") or cars["country"],
        "section": form.get("section") or cars["section"],
        "main": form["main"],
        "more": form["more"],
        "only_new": bool(form.get("only_new")),
        "found": search.session()["found"],
        "incomplete": search.session()["incomplete"],
        "catalogs": cars["catalogs"],
        "searches": searches,
        "url": search_url(form),
    }


def _text(value):
    if isinstance(value, list):
        return str(value[0]).strip() if value else ""
    return "" if value is None else str(value).strip()


def _list(value):
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    text = _text(value)
    return [text] if text else []


def _digits(value):
    return "".join(ch for ch in _text(value) if ch.isdigit())


def _slug(value):
    return quote(_text(value).upper().replace(" ", "_"), safe="")


def search_url(form):
    """Build a banzai24 search address from filter names read on the live site."""
    main = {row["id"]: row.get("value") for row in form.get("main") or []}
    more = {row["id"]: row.get("value") for row in form.get("more") or []}
    make = _text(main.get("make"))
    models = _list(main.get("model"))
    path = "/en"
    if make:
        path += "/" + _slug(make)
        if models:
            path += "/" + _slug(models[0])
    query = []

    def add(key, value):
        if value:
            query.append(key + "=" + quote(str(value), safe=""))

    def add_many(key, values):
        for value in values:
            add(key, value)

    add("yearStart", _digits(main.get("y1")))
    add("yearEnd", _digits(main.get("y2")))
    add("mileageStart", _digits(main.get("k1")))
    add("mileageEnd", _digits(main.get("k2")))
    add("steeringWheelSide", _text(more.get("wheel")))
    add("engineCapacityStart", _text(more.get("cc1")))
    add("engineCapacityEnd", _text(more.get("cc2")))
    add("enginePowerStart", _digits(more.get("hp1")))
    add("enginePowerEnd", _digits(more.get("hp2")))
    add_many("transmissions", _list(more.get("gear")))
    add_many("drivetrains", _list(more.get("drive")))
    add_many("color", _list(more.get("color")))
    add("lotNumber", _text(more.get("lot")))
    add_many("auctions", _list(more.get("house")))
    add("modelGrade", _text(more.get("mod")))
    add("modelType", _text(more.get("body")))
    add_many("gradeOrigin", _list(more.get("rating")))
    add_many("status", _list(more.get("status")))
    tags = _list(more.get("tag"))
    if form.get("only_new") and "4" not in tags:
        tags.append("4")
    add_many("tag", tags)
    for extra in models[1:]:
        add("models", extra.upper().replace(" ", "_"))
    add("source", form.get("section") or "auctions")
    add("countryISO", form.get("country") or "JP")
    return "https://banzai24.com" + path + (("?" + "&".join(query)) if query else "")


def find_cars(url, form=None, searches=None):
    urls = url if isinstance(url, list) else [url]
    host_ok = bool(urls) and all(isinstance(item, str) and item.startswith("https://banzai24.com/") for item in urls)
    if not host_ok:
        return {"ok": False, "found": 0, "incomplete": False, "urls": urls}
    result = search.find(urls)
    kept = form if isinstance(form, dict) and form.get("main") else form_from_url(urls[0])
    rows = searches if isinstance(searches, list) else []
    if not rows:
        rows = [{"title": "", "url": item, "key": item} for item in urls]
    search.remember(kept, rows)
    return result


def clear_search():
    search.clear()
    return cars_form()


def lot_url_ok(url):
    return live.lot_url_ok(url)


def listing(url):
    return live.listing(url)


def _auction_when(where):
    found = re.search(r"(\d{2})\.(\d{2})\.(\d{4})(?:\s+(\d{2}):(\d{2}))?", where or "")
    if not found:
        return ""
    day, month, year, hour, minute = found.groups()
    return "%s-%s-%s %s:%s" % (year, month, day, hour or "00", minute or "00")


def _live_row(lot):
    grade = lot.get("grade") or ""
    year = lot.get("year") or ""
    mileage = lot.get("mileage") or ""
    bits = [part for part in (year, mileage) if part]
    return {
        "id": lot["id"],
        "title": lot.get("title") or "",
        "sub": " · ".join(bits),
        "where": lot.get("where") or "",
        "why": "",
        "yen": None,
        "eur": None,
        "year": year,
        "mileage": mileage,
        "grade": grade,
        "grade_hidden": not grade,
        "when": _auction_when(lot.get("where") or ""),
    }


def ranking():
    cars = [_live_row(lot) for lot in search.session()["cars"]]
    cars.sort(key=lambda car: (car["when"] == "", car["when"], car["id"]))
    return {
        "sample": False,
        "scored": False,
        "weights": fixtures()["weights"],
        "more_count": max(0, len(cars) - 20),
        "cars": cars,
    }


FAVOURITES = os.path.join(HERE, "favourites.json")


def _favourite_store():
    if not os.path.isfile(FAVOURITES):
        return {"ids": [], "cars": {}}
    try:
        with open(FAVOURITES, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return {"ids": [], "cars": {}}
    if not isinstance(raw, dict):
        return {"ids": [], "cars": {}}
    ids = [str(item).strip() for item in raw.get("ids") or [] if str(item).strip()]
    cars = raw.get("cars") if isinstance(raw.get("cars"), dict) else {}
    return {"ids": ids, "cars": cars}


def _favourite_ids():
    return _favourite_store()["ids"]


def _save_favourites(ids, cars):
    with open(FAVOURITES, "w", encoding="utf-8") as f:
        json.dump({"ids": ids, "cars": cars}, f, ensure_ascii=False, indent=2)
        f.write("\n")


def favourites():
    data = ranking()
    store = _favourite_store()
    live = {car["id"]: car for car in data["cars"]}
    rows = []
    for car_id in store["ids"]:
        car = live.get(car_id) or store["cars"].get(car_id)
        if car:
            rows.append(car)
    return {
        "sample": False,
        "weights": data["weights"],
        "ids": [car["id"] for car in rows],
        "cars": rows,
    }


def add_favourite(car_id):
    wanted = (car_id or "").strip()
    known = {car["id"]: car for car in ranking()["cars"]}
    store = _favourite_store()
    if wanted not in known and wanted not in store["cars"]:
        out = favourites()
        out["ok"] = False
        return out
    ids = store["ids"]
    cars = store["cars"]
    if wanted in known:
        cars[wanted] = known[wanted]
    if wanted not in ids:
        ids.append(wanted)
    _save_favourites(ids, cars)
    out = favourites()
    out["ok"] = True
    return out


def remove_favourite(car_id):
    wanted = (car_id or "").strip()
    store = _favourite_store()
    ids = [item for item in store["ids"] if item != wanted]
    cars = {key: value for key, value in store["cars"].items() if key != wanted}
    _save_favourites(ids, cars)
    out = favourites()
    out["ok"] = True
    return out


REPORT_WAIT = 2.4
_report_jobs = {}


def _ready_report(row):
    out = dict(row)
    out["ok"] = True
    out["status"] = "ready"
    out["progress"] = 100
    out["sample"] = bool(fixtures().get("sample"))
    out["weights"] = fixtures()["weights"]
    return out


def _ranking_car(car_id):
    for car in ranking()["cars"]:
        if car["id"] == car_id:
            return car
    return None


def _car_score(car, weights):
    total = sum(weights.values()) or 1
    parts = (("need", car["need"]), ("speed", car["speed"]), ("grade", car["grade"]), ("cond", car["cond"]))
    return round(100 * sum((weights[key] / total) * value for key, value in parts))


def _car_parts(car, weights):
    total = sum(weights.values()) or 1
    out = []
    for key in ("need", "speed", "grade", "cond"):
        share = round(100 * weights[key] / total)
        value = car[key]
        out.append({
            "key": key,
            "points": round(value * share),
            "share": share,
            "width": round(value * 100),
        })
    return out


def _has_score_parts(car):
    return all(isinstance(car.get(key), (int, float)) for key in ("need", "speed", "cond")) and isinstance(car.get("grade"), (int, float))


def _report_from_car(car):
    if not _has_score_parts(car):
        return None
    weights = fixtures()["weights"]
    score = _car_score(car, weights)
    words = labels("el")
    if score >= 80:
        verdict = words["band_high"]
    elif score >= 50:
        verdict = words["band_mid"]
    else:
        verdict = words["band_low"]
    facts = " · ".join(part for part in (car.get("sub"), car.get("where")) if part)
    return {
        "car_id": car["id"],
        "score": score,
        "title": car["title"],
        "facts": facts,
        "verdict": verdict,
        "yen": car.get("yen"),
        "eur": car.get("eur"),
        "summary": car.get("why") or "",
        "banzai24": [],
        "other": [],
        "parts": _car_parts(car, weights),
        "lot_url": fixtures()["report"].get("lot_url") or "",
    }


def _loading(car_id, progress):
    return {
        "ok": False,
        "status": "loading",
        "progress": progress,
        "sample": bool(fixtures().get("sample")),
        "car_id": car_id,
    }


def request_report(car_id=""):
    wanted = (car_id or "").strip()
    current = report(wanted)
    if current.get("status") == "ready":
        return current
    car = _ranking_car(wanted)
    if car and _has_score_parts(car) and wanted not in _report_jobs:
        _report_jobs[wanted] = time.time()
    return report(wanted)


def report(car_id=""):
    data = fixtures()
    row = data["report"]
    wanted = (car_id or "").strip()
    if not wanted or wanted == row.get("car_id"):
        return _ready_report(row)
    started = _report_jobs.get(wanted)
    car = _ranking_car(wanted)
    if car and _has_score_parts(car) and started and time.time() - started >= REPORT_WAIT:
        built = _report_from_car(car)
        if built:
            return _ready_report(built)
    if car and _has_score_parts(car) and started:
        progress = min(99, int(100 * (time.time() - started) / REPORT_WAIT))
        return _loading(wanted, progress)
    return {
        "ok": False,
        "status": "missing",
        "progress": 0,
        "sample": False,
        "car_id": wanted,
    }


SETTINGS_FILE = os.path.join(HERE, "settings.json")
PROMPT_IDS = ("sheet", "full", "plan")
COST_KEYS = (
    "yen_per_eur",
    "auction_fee_yen",
    "agent_fee_yen",
    "inland_yen",
    "freight_eur",
    "insurance_pct",
    "duty_pct",
    "vat_pct",
    "registration_eur",
    "preparation_eur",
    "min_profit_pct",
)


def _settings_store():
    if not os.path.isfile(SETTINGS_FILE):
        return {}
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _save_settings_store(store):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False, indent=2)
        f.write("\n")


def _mask_key(value, fallback):
    text = str(value or "").strip()
    if not text or text == fallback or set(text) <= {"•"}:
        return fallback
    tail = text[-4:] if len(text) >= 4 else ""
    return ("•" * 16) + tail


def _prompt_text(prompt_id, store):
    saved = store.get("prompts") if isinstance(store.get("prompts"), dict) else {}
    if prompt_id in saved and isinstance(saved.get(prompt_id), str):
        return saved[prompt_id]
    return fixtures().get("prompts", {}).get(prompt_id) or ""


def settings():
    data = fixtures()
    base = data["settings"]
    store = _settings_store()
    account = login_status()
    return {
        "sample": bool(data.get("sample")),
        "logged_in": account["logged_in"],
        "phone_masked": account["phone_masked"],
        "connected_until": account["connected_until"],
        "ai_provider": store.get("ai_provider") or base["ai_provider"],
        "ai_model": store.get("ai_model") or base["ai_model"],
        "ai_providers": base.get("ai_providers") or [],
        "ai_key_masked": store.get("ai_key_masked") or base["ai_key_masked"],
        "ai_ok": bool(base.get("ai_ok")),
        "prompts": {prompt_id: _prompt_text(prompt_id, store) for prompt_id in PROMPT_IDS},
    }


def _ai_models(provider):
    for row in fixtures()["settings"].get("ai_providers") or []:
        if row.get("name") == provider:
            return [str(item) for item in row.get("models") or []]
    return []


def save_ai(provider, model, key):
    store = _settings_store()
    current = settings()
    wanted_provider = str(provider or "").strip()
    wanted_model = str(model or "").strip()
    models = _ai_models(wanted_provider)
    if wanted_provider and models:
        store["ai_provider"] = wanted_provider
        store["ai_model"] = wanted_model if wanted_model in models else models[0]
    else:
        store["ai_provider"] = current["ai_provider"]
        store["ai_model"] = current["ai_model"]
    store["ai_key_masked"] = _mask_key(key, current["ai_key_masked"])
    _save_settings_store(store)
    out = settings()
    out["ok"] = True
    return out


def test_ai():
    out = settings()
    out["ok"] = bool(out.get("ai_ok"))
    return out


def login_status():
    out = login.status()
    out["phone"] = _settings_store().get("phone") or ""
    return out


def login_start(phone):
    wanted = login.clean_phone(phone)
    if wanted:
        store = _settings_store()
        store["phone"] = wanted
        _save_settings_store(store)
    login.start(phone)
    return login_status()


def login_code(code):
    login.verify(code)
    return login_status()


def login_cancel():
    login.cancel()
    return login_status()


def logout():
    login.logout()
    out = settings()
    out["ok"] = True
    return out


def save_prompt(prompt_id, text):
    wanted = str(prompt_id or "").strip()
    if wanted not in PROMPT_IDS:
        out = settings()
        out["ok"] = False
        return out
    store = _settings_store()
    prompts = store.get("prompts") if isinstance(store.get("prompts"), dict) else {}
    prompts[wanted] = "" if text is None else str(text)
    store["prompts"] = prompts
    _save_settings_store(store)
    out = settings()
    out["ok"] = True
    return out


def buying_plan(budget=""):
    data = fixtures()
    row = dict(data["plan"])
    row["sample"] = bool(data.get("sample"))
    row["budget"] = budget
    return row


def costs():
    data = fixtures()
    base = dict(data["costs"])
    saved = _settings_store().get("costs")
    if isinstance(saved, dict):
        for key in COST_KEYS:
            if key in saved and saved[key] not in (None, ""):
                base[key] = saved[key]
    base["sample"] = bool(data.get("sample"))
    return base


def save_costs(values):
    incoming = values if isinstance(values, dict) else {}
    store = _settings_store()
    current = costs()
    saved = {}
    for key in COST_KEYS:
        raw = incoming.get(key, current.get(key))
        text = str(raw).strip().replace(".", "").replace(",", ".")
        try:
            number = float(text)
        except ValueError:
            number = current.get(key)
        if number is None:
            number = fixtures()["costs"][key]
        saved[key] = int(number) if float(number).is_integer() else number
    store["costs"] = saved
    _save_settings_store(store)
    out = costs()
    out["ok"] = True
    return out


def reset_prompt(prompt_id):
    wanted = str(prompt_id or "").strip()
    if wanted not in PROMPT_IDS:
        out = settings()
        out["ok"] = False
        return out
    store = _settings_store()
    prompts = store.get("prompts") if isinstance(store.get("prompts"), dict) else {}
    prompts.pop(wanted, None)
    store["prompts"] = prompts
    _save_settings_store(store)
    out = settings()
    out["ok"] = True
    return out
