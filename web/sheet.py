"""The auction sheet block of the Full check: the facts list and the table of what the sheet writes.

Names and sentences come from labels.json, and the words to look for from parts.json. Japanese stays in the
"mark" column. The sheet notes that the model explained give a part, a mark and a meaning. Older reports have
only the translated note, so they show that.
"""
import json, os, re, unicodedata

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parts.json"), encoding="utf-8") as _f:
    _BOOK = json.load(_f)

JAPANESE = "\u3040-\u30ff\u31f0-\u31ff\u3400-\u9fff\uff66-\uff9f"
GREEK = "\u0370-\u03ff\u1f00-\u1fff"
GROUPS = ("frame", "body", "other")


def bare(text):
    """Lower case, full width, without accents."""
    parts = unicodedata.normalize("NFD", unicodedata.normalize("NFKC", str(text or "")).lower())
    return "".join(char for char in parts if not unicodedata.combining(char))


def _finds(patterns, text):
    return any(re.search(bare(pattern) if not pattern.startswith("^") else "^" + bare(pattern[1:]), text) for pattern in patterns)


def capital(text):
    return text[:1].upper() + text[1:]


def _sentence(text):
    text = capital(str(text or "").strip())
    return text if not text or text[-1] in ".!;?" else text + "."


def _has(letters, text):
    return bool(re.search("[%s]" % letters, str(text or "")))


def _greek(text):
    """The Greek part of "sign (translation)" or "sign: translation". Empty when there is none."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    inner = re.search(r"\(([^()]*[%s][^()]*)\)\s*$" % GREEK, text)
    if inner and not _has(GREEK, text[:inner.start()]):
        return inner.group(1).strip()
    if ":" in text and not _has(GREEK, text.split(":", 1)[0]):
        text = text.split(":", 1)[1].strip()
    text = re.sub(r"\s*\([^()]*\)", "", text).strip()
    return text if _has(GREEK, text) and not _has(JAPANESE, text) else ""


# --- parts ---

def find_part(*texts):
    """(key, end, side) of the first text that names a known part. The key is empty for a part without a fixed name."""
    for text in texts:
        plain = bare(re.sub(r"\([^()]*\)", " ", unicodedata.normalize("NFKC", str(text or ""))))
        for body in dict.fromkeys((plain, bare(text))):
            for item in _BOOK["parts"]:
                if _finds(item["find"], body):
                    if not item["key"]:
                        return ("", "", "")
                    where = " ".join([plain] + [bare(re.sub(r"\([^()]*\)", " ", str(more or ""))) for more in texts])
                    return (item["key"],) + _place(item, where)
    return ("", "", "")


def _place(item, text):
    places = _BOOK["places"]
    end = side = ""
    if item["place"] in ("both", "end"):
        named = [name for name in ("front", "rear", "middle") if _finds(places[name], text)]
        end = named[0] if len(named) == 1 and (named[0] != "middle" or item["key"] == "pillar") else ""
    if item["place"] in ("both", "side"):
        named = [name for name in ("right", "left") if _finds(places[name], text)]
        side = named[0] if len(named) == 1 else ""
    return end, side


def _entry(key):
    return next(item for item in _BOOK["parts"] if item["key"] == key)


def part_name(part, words):
    key, end, side = part
    gender = _entry(key)["gender"]
    if key == "unknown":
        spot = " ".join(words[label] for label in (side and "at_" + side, end and "at_" + end) if label)
        return capital((spot + ", " if spot else "") + words["part_unknown"])
    bits = [words["place_%s_%s" % (side, gender)] if side else "", words["place_%s_%s" % (end, gender)] if end else "", words["part_" + key]]
    return capital(" ".join(bit for bit in bits if bit))


def _shared_name(parts, words):
    """One name for parts that share a row: both sides of one part, or both ends of the bumper, go together."""
    names, left = [], list(parts)
    while left:
        key, end, side = left[0]
        same = [part for part in left if part[0] == key]
        pair = [part for part in same if part[1] == end and part[2]]
        if key == "bumper" and {part[1] for part in same} >= {"front", "rear"}:
            taken, name = same, words["part_bumper_many"]
        elif side and {part[2] for part in pair} == {"right", "left"} and words.get("part_%s_many" % key):
            taken, gender = pair, _entry(key)["gender"]
            front = words["place_%s_%s_many" % (end, gender)] + " " if end else ""
            both = words["both_sides_" + gender]
            name = front + words["part_%s_many" % key] + (", " + both if len(pair) == len(parts) else " (%s)" % both)
        else:
            taken, name = [left[0]], part_name(left[0], words)
        left = [part for part in left if part not in taken]
        names.append(name)
    return capital(", ".join([names[0]] + [name[:1].lower() + name[1:] for name in names[1:]]))


# --- marks ---

def _mark(sign):
    """(shown sign, entry of the mark). The entry is empty when the sign has no fixed meaning."""
    text = re.sub(r"\s*[(\[][^()\[\]]*[)\]]", "", unicodedata.normalize("NFKC", str(sign or ""))).strip()
    last = text.split(" ")[-1]
    for item in _BOOK["marks"]:
        if text in item["find"] or last in item["find"] and _has(JAPANESE, text):
            return (last if last in item["find"] else text), item
    return text, None


def only_surface(signs):
    """True when every sign is a scratch, a dent or a stone chip."""
    entries = [_mark(sign)[1] for sign in signs]
    return bool(entries) and all(entry and (entry.get("family") in ("scratch", "dent", "dent_scratch") or entry["key"] == "chip") for entry in entries)


def _agree(key, gender, many, words):
    return words.get("mark_%s_%s%s" % (key, gender, "_many" if many else "")) or words["mark_" + key]


class _Row:
    def __init__(self, group, part=None, name=""):
        self.group, self.part, self.name = group, part, name
        self.marks, self.notes, self.extra = {}, [], []

    def add(self, sign, entry, means=""):
        old = self.marks.get(sign)
        self.marks[sign] = (entry, means or (old[1] if old else ""))

    def signs(self):
        return sorted(self.marks, key=lambda sign: (self.marks[sign][0] or {}).get("weight", 99))

    def means(self, words, gender, many):
        out, families = [], set()
        for sign in self.signs():
            entry, own = self.marks[sign]
            family = (entry or {}).get("family")
            if not own and family in families:
                continue
            families.add(family)
            text = _sentence(own or (_agree(entry["key"], gender, many, words) if entry else words["mark_unexplained"]))
            if not any(bare(text)[:-1] in bare(old) for old in out):
                out = [old for old in out if bare(old)[:-1] not in bare(text)] + [text]
        return " ".join(out + [text for text in self.extra if not any(bare(text)[:-1] in bare(old) for old in out)])


def _doubt(text, words):
    """What the reading could not tell about the part, such as front or rear."""
    inner = re.search(r"\(([^()]*)\)", str(text or ""))
    unread = bare(words["unreadable"])
    return _sentence(inner.group(1)) if inner and unread in bare(inner.group(1)) and not _has(JAPANESE, inner.group(1)) else ""


def _collect(findings, notes, words):
    rows = {}

    def row_of(part, name="", group="other"):
        if part[0]:
            return rows.setdefault(part, _Row(_entry(part[0])["group"], part))
        return rows.setdefault(bare(name), _Row(group, None, capital(name)))

    for item in findings.get("marks") or []:
        if not isinstance(item, dict) or not re.search(r"[^\d\s.\u00d7x]", str(item.get("code") or "")):
            continue
        sign, entry = _mark(item.get("code"))
        part = find_part(item.get("panel"), item.get("side"))
        name = _greek(item.get("panel"))
        if not part[0] and not name:
            continue
        row = row_of(part, name, "body")
        row.add(sign, entry, "" if entry else _greek(item.get("meaning")))
        doubt = _doubt(item.get("panel"), words)
        if doubt and doubt not in row.extra:
            row.extra.append(doubt)

    written = [bare(item.get("japanese")) for item in findings.get("notes") or [] if isinstance(item, dict)]
    for item in findings.get("repaint_or_repair") or []:
        if not isinstance(item, dict):
            continue
        sign, entry = _mark(item.get("sign"))
        part = find_part(item.get("where"), item.get("sign"))
        if not part[0] or not sign or bare(words["sheet_grade"]) in bare(item.get("where")):
            continue
        row = row_of(part)
        own = ""
        if not entry:
            inner = re.search(r"\(([^()]*[%s][^()]*)\)" % GREEK, str(item.get("sign") or ""))
            own = inner.group(1) if inner else ""
        row.add(sign, entry, own)
        if part[0] == "unknown":
            row.extra = [words["part_unknown_which"]]

    told = {bare(item.get("note")) for item in notes or []}
    for item in notes or []:
        sign, entry = _mark(item["mark"])
        part = find_part(item["part"], item["note"])
        faulty = _finds(_BOOK["faults"], bare(item["note"]))
        row = row_of(("", "", "") if faulty else part, item["part"], "other")
        row.add(sign, entry, item["means_el"])
        row.notes.append(item["note"])
        if part[0] == "unknown":
            row.extra = [words["part_unknown_which"]]

    for item in findings.get("notes") or []:
        text = str(item.get("japanese") or "") if isinstance(item, dict) else ""
        if not text or bare(text) in told or _finds(_BOOK["not_condition"], bare(text)):
            continue
        shown = re.sub(r"\s*[(\[][^()\[\]]*[A-Za-z]{3}[^()\[\]]*[)\]]", "", text).strip()
        greek = str(item.get("greek") or "").strip()
        part = find_part(text)
        same = [row for row in rows.values() if row.part and row.part[0] == part[0] and part[0] and part[1] in ("", row.part[1])
                and part[2] in ("", row.part[2]) and any(bare(sign) in bare(text) for sign in row.marks)]
        if same:
            for row in same:
                row.notes.append(text)
            continue
        if not greek:
            row = rows.setdefault("untranslated", _Row("other", None, words["sheet_notes"]))
            row.add(shown, None, words["sheet_untranslated"])
            row.notes.append(text)
            continue
        head, _, rest = greek.partition(": ")
        name = head if rest and len(head.split()) <= 4 and not _has(JAPANESE, head) else ""
        means = rest if name else re.sub(r"\s*\([^()]*[%s][^()]*\)" % JAPANESE, "", greek)
        if part[0] and _entry(part[0])["group"] == "frame" and (part[0] != "unknown" or part[2]):
            row = rows.setdefault(part, _Row("frame", part))
        else:
            row = rows.setdefault(bare(text), _Row("other", None, capital("" if name.isupper() else name) or words["sheet_note"]))
        row.add(shown, None, means)
        row.notes.append(text)
    return list(rows.values())


def _other_order(row, words):
    text = bare(" ".join(row.notes + list(row.marks)))
    if _finds(_BOOK["faults"], text):
        return 0
    if row.part and row.part[0] == "windscreen":
        return 1
    if _finds(_BOOK["cabin"], text):
        return 3
    return 4 if row.name in (words["sheet_note"], words["sheet_notes"]) else 2


def table(findings, notes, words):
    """Rows of "what the sheet writes", in three groups. Body parts with the same marks and meaning share a row."""
    if not isinstance(findings, dict):
        return []
    rows = _collect(findings, notes, words)
    frame = sorted((row for row in rows if row.group == "frame"), key=lambda row: _BOOK["frame_order"].index(row.part[0]))
    body = sorted((row for row in rows if row.group == "body"), key=lambda row: min((entry or {}).get("weight", 99) for entry, _ in row.marks.values()))
    other = sorted((row for row in rows if row.group == "other"), key=lambda row: _other_order(row, words))
    shared = {}
    for row in body:
        own = tuple(sorted(text for _, text in row.marks.values()))
        key = (tuple(row.signs()), own, tuple(row.extra)) if row.part else (row.name,)
        shared.setdefault(key, []).append(row)
    out = []
    for group, batches in (("frame", [[row] for row in frame]), ("body", list(shared.values())), ("other", [[row] for row in other])):
        lines = []
        for batch in batches:
            parts = [row.part for row in batch if row.part]
            genders = {_entry(part[0])["gender"] for part in parts} or {"n"}
            gender = genders.pop() if len(genders) == 1 else "n"
            lines.append({
                "part": _shared_name(parts, words) if len(parts) > 1 else part_name(parts[0], words) if parts else batch[0].name,
                "mark": " · ".join(batch[0].signs()),
                "means": batch[0].means(words, gender, len(parts) > 1),
                "parts": [list(part) for part in parts],
                "notes": [note for row in batch for note in row.notes],
            })
        if lines:
            out.append({"key": group, "rows": lines})
    count = 0
    for block in out:
        for line in block["rows"]:
            count += 1
            line["id"] = "sheet-line-%d" % count
    return out


# --- facts ---

def month_year(value):
    """04/2024 from any form that a reading gives. A year alone stays a year."""
    if isinstance(value, dict):
        value = json.dumps(value)
    text = str(value or "")
    pair = re.search(r"\b(20\d\d|19\d\d)[-./](\d{1,2})\b", text)
    if pair:
        year, month = pair.groups()
    else:
        pair = re.search(r"\b(\d{1,2})/(20\d\d|19\d\d)\b", text)
        month, year = pair.groups() if pair else (None, None)
    if not pair:
        named = re.search(r"'?\"?year'?\"?: ?'?\"?(\d{4}).*?month'?\"?: ?'?\"?(\d{1,2})", text)
        year, month = named.groups() if named else (None, None)
    if year and 1 <= int(month) <= 12:
        return "%02d/%s" % (int(month), year)
    alone = re.search(r"\b(20\d\d|19\d\d)\b", text)
    return alone.group(1) if alone else ""


def colour(value, words):
    text = bare(value)
    name = next((words["color_" + key].lower() for key, find in _BOOK["colours"].items() if _finds(find, text)), "")
    if _finds(_BOOK["pearl"], text):
        name = (name + " " + words["color_pearl"]).strip()
    return name or _greek(value)


def _equipment(items, fallback):
    names, known = [], 0
    for item in items or []:
        text = str(item.get("name") or item.get("item") or "") if isinstance(item, dict) else str(item)
        if _finds(_BOOK["standard_equipment"], bare(text)):
            continue
        greek = _greek(text)
        name = greek or (text if re.fullmatch(r"[A-Z][A-Za-z0-9 ]*", text) else "")
        known += bool(name)
        names.append(re.sub(r"(\d)\.(\d)", r"\1,\2", name[:1].lower() + name[1:] if _has(GREEK, name[:1]) else name))
    if not names or known * 3 < len(names) * 2:
        return fallback
    names = [name for name in dict.fromkeys(names) if name]
    sets = [set(re.findall(r"\w+", bare(name))) for name in names]
    kept = [name for name, words_ in zip(names, sets) if not any(words_ < other for other in sets)]
    return capital(", ".join(kept)) + "."


def facts(report, words, use_text):
    """The list beside the sheet image, only from the sheet reading."""
    findings = report.get("sheet_findings")
    if not isinstance(findings, dict):
        return []
    unread = lambda value: str(value or "").strip().lower() in ("", "unreadable", "unknown", "none")
    greek = report.get("sheet_el") or {}
    grades = [str(findings.get("grade_overall") or findings.get("grade") or "").strip()]
    for key, label in (("exterior_grade", "sheet_exterior"), ("interior_grade", "sheet_interior")):
        if not unread(findings.get(key)):
            grades.append(words[label] + " " + str(findings[key]))
    tint = colour(findings.get("colour"), words)
    code = "" if unread(findings.get("colour_code")) else str(findings["colour_code"])
    digits = re.sub(r"\D", "", str(findings.get("mileage_km") or ""))
    missing = findings.get("missing_items") or []
    rows = [
        ("chassis", "sheet_chassis", report.get("chassis")),
        ("type", "sheet_type", findings.get("model_type")),
        ("first", "sheet_first", month_year(findings.get("first_registration"))),
        ("mileage", "sheet_mileage", "{:,}".format(int(digits)).replace(",", ".") if digits else ""),
        ("grade", "sheet_grade", " · ".join(part for part in grades if not unread(part))),
        ("colour", "sheet_colour", tint + (" (%s)" % code if tint and code else code)),
        ("use", "sheet_use", "" if unread(findings.get("use_history")) else use_text(findings["use_history"])),
        ("missing", "sheet_missing", (greek.get("missing") or ", ".join(filter(None, map(_greek, missing)))) if missing else words["sheet_nothing"]),
        ("equipment", "sheet_equipment", _equipment(findings.get("equipment"), greek.get("equipment") or "")),
    ]
    return [{"id": "sheet-fact-" + key, "key": key, "name": words[label], "value": words["unreadable"] if unread(value) else str(value).strip()}
            for key, label, value in rows if key != "equipment" or value]


# --- links from a claim to its lines ---

_FACT_WORDS = (("grade", "sheet_grade"), ("mileage", "sheet_mileage"), ("use", "sheet_use"), ("colour", "sheet_colour"), ("equipment", "sheet_equipment"), ("missing", "sheet_missing"), ("chassis", "sheet_chassis"), ("type", "sheet_type"), ("first", "sheet_first"))


def lines_for(ref, quote, groups, rows, findings):
    """The ids on the page that a piece of sheet evidence comes from. Empty when the sheet block does not show it."""
    note, name = bare(quote).strip(), bare(ref)
    lines = [line for group in groups for line in group["rows"]]
    hit = [line["id"] for line in lines if any(bare(text) == note for text in line["notes"])]
    if hit or not note:
        return hit
    shown = {item["key"]: item for item in rows}
    findings = findings or {}
    saved = {"grade": ("grade", "grade_overall", "interior_grade", "exterior_grade"), "mileage": ("mileage_km",), "use": ("use_history",), "colour": ("colour", "colour_code"), "type": ("model_type",)}
    for key, _ in _FACT_WORDS:
        label = bare(shown[key]["name"])[:5] if key in shown else ""
        if label and label in name:
            return [shown[key]["id"]]
    sign = _mark(quote)[0]
    part = find_part(ref)
    marked = [line for line in lines if sign in line["mark"].split(" · ")]
    if part[0]:
        same = [line["id"] for line in marked if any(own[0] == part[0] and part[1] in ("", own[1]) and part[2] in ("", own[2]) for own in line["parts"])]
        if same:
            return same
    if marked and not ref:
        return [line["id"] for line in marked]
    for key, fields in saved.items():
        if key in shown and any(note == bare(findings.get(field)) for field in fields):
            return [shown[key]["id"]]
    if any(note in bare(item) for item in findings.get("equipment") or []) and "equipment" in shown:
        return [shown["equipment"]["id"]]
    loose = [line["id"] for line in lines if any(note in bare(text) for text in line["notes"])]
    return loose
