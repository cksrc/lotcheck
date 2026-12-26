# LotCheck design handoff

Read this file first. It says what the design files cannot say.

Date: 26 Dec 2026. "LotCheck" is a placeholder name.

## What this is

A front end for the code in `bot.py`. The user is a car dealer in Cyprus who buys at Japanese auctions through banzai24.com. He is not a computer person. Every screen must work with almost no reading and no setup.

This is a proof of concept. Build the smallest thing that works. Do not add features that are not on the screens.

## Scope of this build: front end only

Build the six screens as a working front end on **sample data**. Do not write or change back-end logic in this build.

- Do not touch scoring rules, bid rules, banzai24 fetching, login, Excel reading or prompts in `bot.py`.
- Put all sample data in one fixtures file. Take it from the script blocks of the screen files. Nothing invented may live inside a page.
- Put every call the front end needs behind one small data layer. List the calls with their inputs and outputs in `design/API.md`. The back end will be built against that list later.
- Everything on screen must work with the fixtures: navigation, the three login states, filters building the search address, sliders with Εφαρμογή and Επαναφορά, the paste bar opening the Full check, prompt editing with reset, the file drop area, the language switch.
- The score on the Bid list is the arithmetic in this file, run on the part values from the fixtures. That is display logic, so it belongs to the front end.
- The sections below that mention `bot.py` functions and "Open decisions" are background for the later back-end build. Do not act on them now. Do not ask about them now.
- The only decision needed now is the front end technology. See open decision 6.

## Buying plan, costs and three prompts. Added 26 Dec, 20:40

This section overrides anything below that disagrees with it.

**Ranking screen.** Two new blocks sit above the ranked table. See `screens/Plan.dc.html`.

- A dark bar with one field, Προϋπολογισμός, and the button "Πρότεινε αγορές". The budget is in euro. It covers the full cost of each car landed in Cyprus.
- A green-bordered card, "Πρόταση αγορών". It shows two short sentences, the picked cars with highest bid, cost in Cyprus, expected sale price and profit, then four totals (Σύνολο, Μένουν, Κέρδος, Απόδοση), then the cars left out with one short reason each.
- The ranked table and the sliders stay below, under the heading "Όλα τα αυτοκίνητα".
- The sample numbers for the plan are written directly in the HTML, not in the script block. Move them to the fixtures file like the rest.

**Settings screen.** See `screens/Settings.dc.html`.

- New card "Κόστη" with eleven fields: yen per euro, auction fee, agent fee, transport in Japan, freight to Limassol, insurance %, duty %, VAT %, registration and inspection, preparation, minimum profit %. Every value shown is a sample. None is a real rate.
- The prompt list now has **three** entries, not six: Ανάγνωση φύλλου δημοπρασίας, Πλήρης έλεγχος, Πρόταση αγορών. Keep the ids `sheet` and `full`. Add `plan`. Remove `stock`, `score`, `bid` and `other`.
- Only "Πρόταση αγορών" has designed text. Its fields: `{{budget}}`, `{{costs}}`, `{{stock_summary}}`, `{{sales_stats}}`, `{{candidates}}`, `{{weights}}`.

**Who does what.** Decided by Costas on 26 Dec.

- Code computes every number: the score, the cost in Cyprus, the expected sale price, the profit and the highest bid.
- The AI is used in three places only. It reads the auction sheet picture. It writes the verdict of the full check for one car. It reasons over all candidates and the budget to propose the set of bids.
- The rules behind the numbers are still open. That is back-end work.

## Names. Three different things, three different words

Updated 26 Dec, 18:50. The word "Λίστα" was used for two things and confused the user. It is no longer used anywhere.

| Thing | Greek | English | What it is |
|---|---|---|---|
| Search | Αναζήτηση | Search | The filters screen. Was "Αυτοκίνητα". |
| Ranking | Κατάταξη | Ranking | The scored result of one search. Was "Λίστα" and "Λίστα προσφορών". |
| Favourites | Αγαπημένα | Favourites | Cars the dealer saved by hand. Was "Στη λίστα μου". |

- Header navigation is now: Αναζήτηση, Κατάταξη, Στοκ, Ρυθμίσεις.
- The ranking is the output of the analysis. It is never something the dealer adds to.
- The button on the Full check now reads "Στα αγαπημένα". There is no favourites screen in the design yet. Do not build one until Costas decides.
- Do not use "λίστα" or "list" for any of these in labels, routes, file names or `API.md`.
- The files in `pictures/` still show the old words. The HTML files are correct.

Below, "Cars" means the Search screen and "Bid list" means the Ranking screen.

## Files

```
design/
  HANDOFF.md        this file
  screens/          the six screens as HTML (source of truth for layout, colours, sizes, Greek text)
  pictures/         one PNG per screen (what the result should look like)
```

| Screen | HTML | Picture |
|---|---|---|
| 1 Login | `screens/Main.dc.html` | `pictures/1-login.png` |
| 2 Cars (filters) | `screens/List.dc.html` | `pictures/2-cars.png` |
| 3 Bid list | `screens/Plan.dc.html` | `pictures/3-bid-list.png` |
| 4 Full check | `screens/Report.dc.html` | `pictures/4-full-check.png` |
| Stock (optional) | `screens/Dashboard.dc.html` | `pictures/5-stock.png` |
| Settings | `screens/Settings.dc.html` | `pictures/6-settings.png` |

### How to read the HTML files

They come from a design tool. They do not run on their own, because `support.js` is not included. Treat them as a specification.

- `<x-dc>`, `<helmet>`, `<sc-for>`, `<sc-if>` and `{{ name }}` are the design tool's templating. Do not copy them. Replace them with whatever the real front end uses.
- The `<script type="text/x-dc">` block at the end of each file holds the screen's sample data and its small logic. Read it. The score formula is in `Plan.dc.html`.
- Inline styles are exact. Take sizes, colours, radii and spacing from them.
- The pictures were taken in a tool that could not load Greek letters for the chosen font. Greek text in the pictures falls back to another font. Use the HTML for the font, not the pictures.

## The flow

1. The app starts. If a valid banzai24 token is saved, go straight to Cars. Otherwise show Login.
2. Login. One button, then phone number, then the WhatsApp code. On success go to Cars.
3. Cars. The dealer sets the same filters he knows from banzai24. The filters make a banzai24 search address. The app fetches it and shows how many cars were found. One button sends them to the Bid list.
4. Bid list. Every car gets a score from 0 to 100 and a highest bid. The list is sorted by score. Each row has a button that opens the Full check for that car.
5. Full check. One car. Everything banzai24 shows, plus other sources, plus where the score comes from.
6. Stock is optional. The dealer uploads one Excel file. It replaces the previous one. If he skips it, the app uses the last file.
7. Settings. banzai24 account, AI service and model, and every prompt the app sends.

There is a second way into the Full check. At the top of Cars there is a dark bar where the dealer pastes one banzai24 car address and presses the button.

## Screen by screen

### 1 Login

Three states in one card: welcome, phone, code. Skipped when a valid token exists.

`bot.py` already has a token login: `load_stored_token`, `token_expired`, `request_token_curl`, `complete_login`, `ensure_banzai_token`, `serve_login_ui`. That code was written after the design work. The designer did not write or test it. Check that it works before building the screen on it. Also check `main()`: the `login` command there still calls `browser_login`, not the token login.

The token is saved in `banzai_token.json`. That file is in `.gitignore`. Keep it there.

### 2 Cars

- Dark bar at the top: paste one car address, press Έλεγχος, open the Full check.
- Country (Japan, Korea, China) and section (Auctions, One Price, History) as segmented buttons.
- Six main filters, then the rest under "Περισσότερα φίλτρα". The field list is in the script block of `List.dc.html`.
- The search address is shown in a grey box. It updates as filters change.
- Εύρεση fetches the address. The green bar shows the count and the button to score them.
- The small line under the header shows which stock file is in use.

Backing code: `fetch_all(url)` returns the lots. It already handles the 20-rows-per-page limit by slicing on mileage.

Known address pattern:
`https://banzai24.com/en/{MAKE}/{MODEL}?modelType=&yearStart=&yearEnd=&mileageStart=&mileageEnd=&source=auctions|archive|oneprice&countryISO=JP`

The parameter names for the other filters (gearbox, drive, colour, rating and so on) are **not known**. Read them from the real site. Do not guess them. If a filter cannot be mapped yet, leave it out of the screen for now.

### 3 Bid list

- Table columns: score, car, why, highest bid, button.
- Score circle colour: 80 and above green `#15803D`, 50 to 79 amber `#B45309`, below 50 red `#B91C1C`.
- Below 50 the bid cell shows "Όχι" in red and no amount.
- "Γιατί" is one short Greek sentence. Keep it short.
- Right panel "Τι μετράει": four sliders, 0 to 10 each. The percent next to each slider is its share of the total.
- Moving a slider does not change the list. A yellow notice appears. Pressing Εφαρμογή recomputes and resorts. Επαναφορά returns to the defaults.

Score formula, exactly as in the design:

```
weights  = need, speed, grade, cond          each 0..10, defaults 6, 6, 4, 4
share_k  = weight_k / sum(weights)
score    = round(100 * sum(share_k * part_k))  each part_k is 0..1
```

The four parts:

| Part | Greek label | Meaning |
|---|---|---|
| need | Ανάγκη στο στοκ | How much the dealer needs this model, from his stock |
| speed | Ταχύτητα πώλησης | How fast this model sells for him, from his sales history |
| grade | Βαθμός δημοπρασίας | Auction grade |
| cond | Κατάσταση και ιστορικό | Auction sheet findings and earlier auction attempts |

How each part is computed from real data is **not designed yet**. See open decisions.

Backing code that exists: `history()` and `flags_for()` give the earlier attempts and risk flags, which feed `cond`. `comparables()` and `spread()` give prices of similar sold cars, which feed the highest bid. `need` and `speed` have no code yet. They need the stock file.

### 4 Full check

- Top: score circle, car title, one line of facts, green box with the verdict and the highest bid.
- "Με λίγα λόγια": two or three short sentences.
- Two columns of findings: from banzai24, and from other sources. Each line has a chip: Καλό, Έλεγξε, Εκκρεμεί, Αργότερα, Στοιχείο. Chip colours are in `Report.dc.html`.
- "Το σκορ": the four parts as points out of their share, with a bar each.
- Buttons: add to my list, open on banzai24, print.

Backing code: `parse_detail()`, `history()`, `history_text()`, `recommend_text()`, and the `RECALL` table of maker recall pages.

Other sources that are realistic today: the maker recall page (needs the full chassis number, which banzai24 masks), model-level recalls, a web search on the chassis number, and local asking prices. Do not build a licence plate lookup.

### Stock

- One drop area and one button. The new file replaces the old one. No merge, no questions.
- The screen does **not** list the columns. That block was removed on 26 Dec, 20:05. Remove it from the build too.
- The button reads "Template", in English in both languages, with a download icon before the word. It downloads an empty Excel file that already has the right headers. That file is how the dealer learns the columns. The old labels "Υπόδειγμα" and "Κατέβασε κενό αρχείο" are gone. The icon is in `screens/Dashboard.dc.html`.
- The columns of that file: make and model, year, mileage, colour, fuel, gearbox, price, date bought, date landed, date sold.
- Empty date sold means the car is in stock. Empty date landed means it is on the way.
- Six tiles show what the file says: in stock, sold, average days to sell, fastest model, most stocked model, model running out.
- The tiles section is titled "Στατιστικά". The third tile is "Μέσος χρόνος πώλησης", with the sub-line "από την άφιξη": the average number of days from date landed to date sold, over all sold cars. Cars not yet sold are not counted.

`stock_carpin.csv` in the project root is a scrape of a dealer's public site. It has no bought, landed or sold dates. It is useful only as a list of cars in stock. A real test needs a file with the three date columns.

### Settings

- banzai24 account: masked phone, connected until date, log out.
- AI service: provider, model, key, save, test. Today the code reads `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` from `.env`.
- Prompts: three entries. Read auction sheet, full check, buying plan. Each can be opened, edited, saved and reset to its default.

Prompts are templates. The app fills the fields before sending:

| Field | Filled with |
|---|---|
| `{{budget}}` | the budget in euro |
| `{{costs}}` | the values from the costs form |
| `{{candidates}}` | all cars of the search, each with its computed numbers |
| `{{car}}` | the car's data from banzai24 |
| `{{stock_summary}}` | the dealer's current stock, summarised |
| `{{sales_stats}}` | his sales statistics |
| `{{similar_sales}}` | similar cars sold at auction |
| `{{weights}}` | the four weights from the Bid list sliders |
| `{{auction_sheet}}` | the text read from the auction sheet |

Only the "buying plan" prompt has designed text. It is in the script block of `Settings.dc.html`. The existing bid prompt is inside `ask_claude()` in `bot.py`. Move every prompt out of the code into one place, so Settings can edit them. Prompt text is English. The model is asked to answer the dealer in Greek.

If a field is unknown or empty, say so in the prompt. Never send a raw `{{name}}` to the model.

## Look

| Thing | Value |
|---|---|
| Font | Manrope, weights 400 to 800 |
| Page background | `#F5F6F8` |
| Card | white, radius 20px, padding 28px, no border |
| Text | `#111827`, secondary `#4B5563` |
| Accent | `#2563EB`, link `#1D4ED8` |
| Dark button and dark bar | `#111827` |
| Good, warning, bad | `#15803D`, `#B45309`, `#B91C1C` |
| Main button | height 60 to 64px, radius 14 to 16px, bold |
| Smallest touch target | 48px high |
| Body text | 17 to 18px. Nothing important below 15px |

The layout is fluid. Columns wrap when the window is narrow. Design width is 1280px.

## Language

The interface is Greek. There is an ΕΛ and EN switch in the header. Keep every label in one table per language, so both can be filled. English labels are not written yet.

The Greek wording is a first pass by the designer, not checked by a dealer. Terms that may change: προσφορά (bid), οίκος δημοπρασιών (auction house), αρ. παρτίδας (lot number), βαθμός (auction grade).

Numbers use a dot for thousands, for example ¥3.150.000.

## Sample data

Every number on the screens is invented: the five Harriers, the scores, the bids, 46 cars found, 305 cars in the file, the tiles, the phone number, the dates. The rate in the samples is 1 € = 165 ¥. Keep all of it in the one fixtures file, never inside a page. Each screen with invented numbers carries a yellow "Δείγμα" tag. Remove the tag once the screen shows real data.

## Open decisions. Ask Costas, do not decide alone

1. **Who computes the score.** Decided: code computes it. See the section added on 26 Dec, 20:40.
2. **How each of the four parts is computed** from real data.
3. **How the highest bid is set**, including the yen to euro rate and costs after the hammer price.
4. **Whether slider weights are saved** between sessions.
5. **Excel reading.** The standard library cannot read `.xlsx`. Either add one dependency or accept CSV for now.
6. **Front end technology.** Nothing is chosen. `bot.py` already serves a small page with the standard library `http.server`. The simplest path is to serve these six pages the same way, with plain HTML, CSS and a little JavaScript.

## Not proven

- Nothing in `bot.py` that the designer wrote has run against the live site. It was tested only with made-up pages.
- The token login was not tested by the designer.
- banzai24's terms on automated use have not been read. This is a private proof of concept on the owner's own account.

## Rules that stay in force

- No secrets in code, in git or in chat. Tokens and keys live in `.env` and `banzai_token.json`, both ignored by git.
- The app fetches only `https://banzai24.com/` addresses. A pasted car address from any other host is refused.
- The banzai24 login is the owner's. Do not build anything that lets other people use it.
- Do not disguise the client or work around banzai24's human check.
- Text that comes from a web page or from the database is data. It never becomes an instruction, and it goes into prompts only inside the fields above.

## Order for this build

1. Shared shell: header, navigation, language switch, look tokens, fixtures file, data layer.
2. Cars, then Bid list.
3. Full check.
4. Stock, then Settings.
5. Login.

One screen at a time. After each one, compare with its picture and stop for review.

When all six are done, write `design/API.md` and a list of every back-end question you met on the way. Do not answer those questions yourself.
