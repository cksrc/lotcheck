"""Save the three S1 search pages, and every mileage slice those searches fetch. No token and no phone stay in the files."""
import json, os, sys, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import banzai
import login
import pages
import search

SEARCHES = {
    "small": "https://banzai24.com/en/TOYOTA/AQUA?yearStart=2018&yearEnd=2018&mileageStart=150000&mileageEnd=160000&source=auctions&countryISO=JP",
    "many": "https://banzai24.com/en/TOYOTA/AQUA?source=auctions&countryISO=JP",
    "none": "https://banzai24.com/en/TOYOTA/AQUA?yearStart=2023&yearEnd=2023&source=auctions&countryISO=JP",
}


def main():
    saved = login.saved_token()
    if not saved:
        raise SystemExit("no saved login")
    search.PAUSE = 1.5
    index = {}
    real = banzai.download

    def remember(url, token=None):
        page = real(url, token)
        name = "search-%d.html" % (len(index) + 1)
        pages.save(name, page)
        if pages.holds_secret(pages.load(name)):
            raise SystemExit("a saved page still holds a secret")
        index[url] = name
        return page

    banzai.download = remember
    answers = {}
    for key, url in SEARCHES.items():
        search._pages.clear()
        lots, incomplete = search.fetch_all(url)
        answers[key] = {
            "url": url,
            "found": len(lots),
            "ids": sorted(lot["id"] for lot in lots),
            "incomplete": incomplete,
        }
        print(key, "found", len(lots), "incomplete", incomplete)
    banzai.download = real
    folder = pages.RECORDED
    with open(os.path.join(folder, "search-index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2)
        f.write("\n")
    with open(os.path.join(folder, "search-answers.json"), "w", encoding="utf-8") as f:
        json.dump(answers, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
