"""Saved banzai24 pages for tests. A kept page holds no token and no phone number."""
import os, re

HERE = os.path.dirname(os.path.abspath(__file__))
RECORDED = os.path.join(HERE, "recorded")


def scrub(page):
    text = page or ""
    text = re.sub(r"__uid=[^;\s\"']+", "__uid=", text)
    text = re.sub(r"\+?357\d{8}", "", text)
    text = re.sub(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", "", text)
    return text


def holds_secret(page):
    text = page or ""
    return bool(re.search(r"\+?357\d{8}", text) or re.search(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", text))


def save(name, page):
    os.makedirs(RECORDED, exist_ok=True)
    path = os.path.join(RECORDED, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(scrub(page))
    return path


def load(name):
    with open(os.path.join(RECORDED, name), encoding="utf-8") as f:
        return f.read()
