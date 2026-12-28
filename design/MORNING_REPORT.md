# Morning report

Overnight run on branch `overnight`. Nothing was pushed. Checkout is still on `overnight`. The owner's stash `loading and translate work` was left in place. The dirty design specs were left uncommitted.

Tests after the last code change: `uv run python -m unittest discover tests` ran 84 tests, all OK. Tests used saved pages. No live banzai24 call and no AI call.

The screenshots below were taken from a local test server on 127.0.0.1, with saved pages and saved model answers. Photo thumbnails in those report shots are blank because the test image is not a real photo. The app server was restarted on 127.0.0.1:8770 so the morning check uses this branch.

## Step 1. Chassis prefix and recall trials

**Status:** done. Findings were committed. Chassis and recall behaviour were not changed.

**Commit:** `6a3855a`

**Tests:** the suite at that point passed. This step added recorded findings, not new behaviour tests.

**Screenshot:** `design/trials/screens/step1-findings.png`

**Check in under a minute:** open `design/trials/step1-findings.md`. The three saved sheets print either seven digits or the short prefix `ZSU60`. None of them print `ZSU60W`. The four Toyota responses are in `design/trials/step1-recall/`.

**Open questions:**
- Should a recall lookup use the page prefix, the short sheet prefix, or both? Default left in code: the page prefix, cut to six characters.
- Toyota answered "not a target" for a made-up number, for both Harrier prefixes, and for a number inside a published glass-repair range. Default: treat that sentence as "no open recall named", not as proof the number is a real car.

## Step 2. Gallery, Greek only, no sentences in code

**Status:** done.

**Commit:** `bf2d7b0`

**Tests:** passed before that commit.

**Screenshot:** `design/trials/screens/step2-gallery.png`

**Check in under a minute:** open a saved report. The photo strip is under the title. The header has no language switch. The page is Greek.

**Open questions:** none new.

## Step 3. Full check verdicts

**Status:** done.

**Commit:** `6d21470`

**Tests:** passed before that commit.

**Screenshot:** `design/trials/screens/step3-verdict.png`

**Check in under a minute:** open the saved Aqua report. The verdict is a word, `Με προσοχή`, because the grade is R. There is no score and no price on that page.

**Open questions:** none new. The forced rule stays: a buy verdict drops to `Με προσοχή` for a repair or repaint sign, an accident grade, or a chassis or model mismatch. `Απόφυγε` stays `Απόφυγε`.

## Step 4. Report quality

**Status:** done. The glossary in the prompts is marked provisional.

**Commit:** `40c4262`

**Tests:** passed before that commit.

**Screenshot:** `design/trials/screens/step4-sources.png`

**Check in under a minute:** on the same report, each reason and flag shows `Σημαίνει:` and a source tag with `Δες το`. The story sits under the title.

**Open questions:**
- Costas still needs to correct `design/GLOSSARY.md` once. Default: the prompts follow the current draft and say it is provisional.

## Step 5. Basket, two buttons, sample Bids page

**Status:** done. No live bid analysis was run in this step. Later step 9 replaced the sample money block with typed-price numbers.

**Commit:** `5a10443`

**Tests:** passed before that commit. After step 9 the Bids page no longer shows the sample Harrier plan. `tests/test_basket.py` was updated in the step 9 commit.

**Screenshot:** `design/trials/screens/step8-ranking.png` shows the star and `Στην ανάλυση`. The Bids screenshot taken later is `design/trials/screens/step5-bids.png`.

**Check in under a minute:** open Κατάταξη. Each car has a star and `+ Στην ανάλυση`. There are no tick boxes. The dark bar shows the basket count. Bids shows that basket.

**Open questions:**
- Keep `Αγαπημένα` in the header? Default: keep it, because the star still needs a page. `Plan.dc.html` does not show that link.

## Step 6. Extra flags from the sheet

**Status:** done. Host trials for items 1 to 4, 10 and 13 were saved. Those sources were not built into the app.

**Commit:** `906e211`

**Tests:** passed, 73 tests at that commit. Later commits added more tests.

**Screenshot:** `design/trials/screens/step6-flags.png`

**Check in under a minute:** on the saved Aqua report, the outside checks include `Πλήρες ιστορικό επί πληρωμή` as `Δεν γίνεται`, with the chassis ready to copy. `Έλεγξε εσύ` includes the delivery mileage line. The Aqua sheet answer has a repair sign, so the paint line for a clean sheet is easier to see on a sheet with no repair marks.

**Open questions:**
- The host trials were one request each, not a full search. Default: leave those sources out of the app until a later decision.
- `vinroku.jp` loaded. `oliac.com` was not called. Default: no decoder host was added.
- A bad or missing hazard reading is not invented. Default: a hazard flag appears only when the sheet reading returns that sign.

Trial notes: `design/trials/hosts/findings.md`.

## Step 7. Stock upload

**Status:** done. One Excel library, `openpyxl`, was added.

**Commit:** `bff2730`

**Tests:** passed, including `tests/test_stock.py` against `tests/fixtures/stock-made-up.xlsx` and `tests/fixtures/stock-answers.json`.

**Screenshot:** `design/trials/screens/step7-stock.png`

**Check in under a minute:** open Στοκ and upload `tests/fixtures/stock-made-up.xlsx`. The tiles should show 3 in stock, 1 on the way, 3 sold, and 20 days average.

**Open questions:**
- `.xls` and `.csv` are not read. Default: only `.xlsx`.
- A row with a bad date is skipped and named by row. Default chosen so a bad sold date cannot turn a car into stock.
- "Most stocked" and "running out" count cars in stock only. Default, because the screen is about what is left.
- Dates on the stock screen are shown as `YYYY-MM-DD`. Default until a Greek short date is chosen.

## Step 8. Quick score

**Status:** done. The limits are in settings numbers, with the G3 values as defaults.

**Commit:** `3877e41`

**Tests:** passed, including `tests/test_score.py`.

**Screenshot:** `design/trials/screens/step8-ranking.png`

**Check in under a minute:** open Κατάταξη after a search. Each car shows a score. The sliders work. With no stock file, the reason says stock or grade is missing.

**Open questions:**
- How to match a search title to a stock model name. Default: the stock model words must appear in the title.
- What "sold per month" means. Default: sold count divided by the number of distinct sold months, at least 1.
- A grade that is not in the G3 list. Default: 0.5, marked unknown.
- A later commit, `e77d84b`, changed the ranking legend so it no longer says `Δώσε bid`.

## Step 9. Cost in Cyprus and highest bid

**Status:** done. Sale price is typed, or taken from the dealer's own sales when there are 3 or more matches. Bazaraki was not requested and was not added to allowed hosts. The 5-year import warning was not built.

**Commit:** `23907d4`, with the layout follow-up `e77d84b`

**Tests:** 84 tests, OK, including `tests/test_money.py`.

**Screenshot:** `design/trials/screens/step9-bids.png`

**Check in under a minute:** open Bids, type `20000` as the sale price, press `Υπολόγισε`. The card shows `Bid έως` and `Κόστος στην Κύπρο`. Tick the origin switch and calculate again: the cost should fall because duty becomes 0.

**Open questions:**
- Confirm the G4 rates with a customs agent. Default: duty 10%, VAT 19%, registration 150 euro, unless Settings already has saved costs.
- Insurance is a percent of the Japan-side euro amount. Default, because G4 names insurance and the saved costs already have `insurance_pct`.
- The similar-auction cap, three quarters of similar sold cars, needs sold prices. Default: no cap tonight, because that would need more auction pages.
- Bazaraki terms and local demand were not read. Default: typed sale price only.
- Two import guides say Cyprus accepts used cars from outside the EU only up to 5 years old. Do not build that warning yet. Default: no warning.

## Counts

- banzai24 requests: 0
- AI calls: 0
- Toyota recall trial requests: 4
- Other host trials: 4

Limits were 300 banzai24 requests and 40 AI calls. Neither limit was reached.
