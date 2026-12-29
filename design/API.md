# LotCheck front-end data layer

The front end calls only these functions in `web/data.py`. Sample values live in `web/fixtures.json`. Labels live in `web/labels.json`.

This list will grow as each screen is built. The back end will later replace the bodies, not the names.

## Calls used by the shared shell

### `labels(lang)`

- Input: `"el"` or `"en"`.
- Output: a flat table of UI strings. Missing English strings fall back to Greek.

### `stock_line()`

- Input: none.
- Output: `{ "count": number, "file_date": string }` for the Cars header line.

### `fixtures()`

- Input: none.
- Output: the whole sample file. Screens should prefer a named call once one exists.

## Calls used by Cars

### `cars_form()`

- Input: none.
- Output: main filters, more filters, only_new, found count, `incomplete`, filter catalogs, saved `searches`, and the search `url`. `found` is null until a search has run. After a search, the filters, the search list, and the address are the ones that produced that result. Catalogs hold the dropdown and multi-select choices. Country and section stay fixed at Japan auctions. Each saved search is one banzai24 address. The filter lists are still sample data.

### `search_url(form)`

- Input: the same shape as `cars_form()`, without `found` and `url`.
- Output: a `https://banzai24.com/` search address.
- Parameters read from the live banzai24 search page and its script: one make in the path, the first model in the path, extra models as repeated `models`, `yearStart`, `yearEnd`, `mileageStart`, `mileageEnd`, `steeringWheelSide`, `engineCapacityStart`, `engineCapacityEnd`, `enginePowerStart`, `enginePowerEnd`, repeated `transmissions`, `drivetrains`, `color`, `lotNumber`, `auctions`, `modelGrade`, `modelType`, `gradeOrigin`, `status`, `tag`, `source`, `countryISO`. `tag=4` is the new-car choice. Make and steering side stay one choice. Model, gearbox, drive, colour, rating, status, tag, and auction house accept more than one.

### `find_cars(url)`

- Input: one search address, or a list of search addresses.
- Output: `{ "ok": bool, "found": number, "incomplete": bool, "urls": [string] }`. The search is downloaded with the saved login. One page holds 20 lots, so a full page is split by mileage, with at most 40 requests per search. Lots from several searches are joined by lot id. `incomplete` is true when the request cap stops the count. Addresses outside `https://banzai24.com/` are refused. The found cars, the filters, and the search list stay for the session. Before the first search, `cars_form()` returns `found: null`.
- `POST /api/search/clear` forgets the session search and returns the empty `cars_form()`.

### `lot_url_ok(url)`

- Input: a pasted car address.
- Output: true only for a banzai24 car address, `https://banzai24.com/<lang>/car/<country>/<id>`.

## Calls used by the Ranking

### `buying_plan(budget)`

- Input: the budget text from the ranking bar.
- Output: the sample purchase proposal: `{ "sample": bool, "budget", "budget_eur", "summary", "picks": [...], "total_eur", "left_eur", "profit_eur", "return_pct", "skipped": [...] }`. Each pick has `title`, `sub`, `yen`, `cost_eur`, `sale_eur`, `profit_eur`. Each skipped car has `title` and `reason`. The sample build returns the fixture plan and does not use the budget to choose cars.

### `ranking()`

- Input: none.
- Output: `{ "sample": false, "scored": false, "weights": {need, speed, grade, cond}, "more_count": number, "cars": [...] }`. Cars are the session search, ordered by auction date. Each car has the banzai24 lot `id`, `title`, `sub`, `where`, `year`, `mileage`, `grade`, and `grade_hidden`. Until the score exists, `why` is empty, `yen` and `eur` are empty, and the page shows a dash. A grade that the search card does not show is `grade_hidden: true`. `more_count` is how many cars sit past the first 20. `sample` is false.

## Calls used by Favourites

### `favourites()`

- Input: none.
- Output: `{ "sample": false, "weights": {need, speed, grade, cond}, "ids": [string], "cars": [...] }`. `cars` are the live ranking rows the dealer saved, in the order they were saved. The ids and the car facts live in `web/favourites.json` on this machine, so a saved car is still shown after a restart.

### `add_favourite(car_id)`

- Input: a ranking car id.
- Output: the same shape as `favourites()`, plus `ok`. An unknown id returns `ok: false` and leaves the saved cars unchanged. Saving the same id twice keeps one row. The saved row keeps the car facts from the live ranking, or from the saved report.

## Calls used by the basket

### `basket()`, `add_to_basket(car_id)`, `add_basket_top(count)`, `add_basket_favourites()`, `remove_from_basket(car_id)`, `clear_basket()`

- Output: `{ "ok", "ids", "cars", "count", "top_x_default", "basket_max", "found", "favourite_count" }`. The basket lives in `web/basket.json`.
- A change that was not saved has `ok: false` and `error`: `unknown` (no search result, favourite or saved report has this id), `full` (`basket_max` cars are in it) or `write` (the file could not be written). The page shows the reason.

### `remove_favourite(car_id)`

- Input: a car id.
- Output: the same shape as `favourites()`, plus `ok: true`.

## Calls used by the Full check

### `report(car_id)`

- Input: a car id, or a banzai24 car address.
- Output: the Full check for that live car when it is ready. Ready shape: `{ "ok": true, "status": "ready", "progress": 100, "sample": false, "car_id", "score", "title", "facts", "verdict", "yen", "eur", "summary", "banzai24": [...], "other": [...], "parts": [...], "lot_url", "weights", "year", "mileage", "color", "grade", "auction", "where", "photos": [url], "sheet_url", "earlier": [...], "history_incomplete": bool, "flags": [string], "recall", "sheet_read": bool, "sheet_error", "sheet_findings", "chassis", "why": [row], "removed_claims": number, "check_by_hand" }`. `why` is the one list of reasons, heaviest first: frame, hazard and grade, then history, faults, recall, costs and good points. Each row is `{ "fact", "level": "danger" or "check" or "cost" or "good", "title_el", "text_el", "means_el", "sources": [...], "origin": "model" or "code" }`. A fact has one row, with the text of the model when it wrote one. A sheet source has `lines`, the ids of its lines in the sheet block. `sheet_facts` is the list beside the sheet image, as `{ "id", "key", "name", "value" }`. `sheet_table` is what the sheet writes, as groups `frame`, `body`, `other` with rows `{ "id", "part", "mark", "means" }`; `web/parts.json` holds the words that name a part or a mark. `checks` is the outside checks only, one row each: `{ "id", "name", "status", "result", "finding": "found" or "none" or "", "finding_el", "href" }`. `finding` is empty when the check gave no answer, and only a finding gets a colour. `auctions` is `{ "rows": [{ "id", "date", "house", "grade", "bid", "result", "tone", "url" }], "note" }`, the earlier auctions and then the auction on the page of the car. `removed_claims` counts the claims left out because their evidence was not in the saved data. Title, facts, photos and the auction sheet image come from the live car page. `heading` is the title as the page shows it, and `facts` is the one line under it: month and year, mileage, colour, grades, auction house. `verdict_reason` is the one reason of the model for its verdict, or the fact that made code lower it; older reports have none. Code writes no meaning line: `means_el` is empty on `code` rows. `earlier` holds the earlier auctions of the same chassis number, oldest first. Each earlier row has `date`, `house`, `price`, `grade`, `where`, and `url`. A look-alike with another chassis number is left out. `history_incomplete` is true when the sales history page shows 20 lots, and the report then does not say the car is at auction for the first time. `flags` are the risk flags. `recall` is the maker recall page from the existing table, or empty. When the sheet is read, `sheet_findings` holds the chassis number, grades, damage marks, repair signs and translated notes, and `chassis` is the number used on the recall link. `sheet_error` is `could not read the sheet` when the reading fails. `verdict` and `summary` come from the full prompt. The local price line stays off the report. Until the score exists, `score`, `yen` and `eur` stay empty, and model text cannot fill them. If the report is not ready, `{ "ok": false, "status": "missing" or "loading", "progress": 0..99, "sample": false, "car_id", "error" }`. A removed car returns `error: "removed"`. `lot_url` and image addresses must start with `https://banzai24.com/`.

### `request_report(car_id)`

- Input: a car id, or a banzai24 car address.
- Output: the same shape as `report(car_id)`. This downloads the live car page and reads the title, facts, photos and sheet image, then the earlier auctions and risk flags, then the sheet reading and the written judgment. The eye on a ranking row and a pasted link open the same report.

## Calls used by Stock

### `stock()`

- Input: none.
- Output: `{ "sample": bool, "file_name", "file_date", "file_count", "in_stock", "on_the_way", "sold", "sold_since", "avg_days", "fastest_model", "fastest_days", "most_model", "most_count", "running_out_model", "running_out_left" }`. Sample values come from the fixtures. If a later sample file was chosen, `file_name` is that name.

`site` is `{ "source", "count", "in_stock", "on_the_way", "read_at", "read_today" }`, the last reading of the dealer's own site. `site_only` is true when no Excel was uploaded and the numbers come from that reading. The site writes no sales, so sold, days and running out have no value then.

### `read_site_stock()`

- Input: none. It reads the two lists of `carpin.com.cy`, cars in stock and arriving cars, and no other address. Every fact is on the list cards, so no car page is opened.
- Output: the same shape as `stock()`. `ok: false` with `stock_site_today` when today was already read, or `stock_site_failed` when the site did not answer. The last copy stays.
- One dated copy per day in `web/stock_site/`: `<day>.xlsx` has the columns of the Excel upload plus one for in stock or on the way, and `<day>.json` holds the time, the request count and the other sites the pages link to. Miles are changed to kilometres.
- Quick score, when no Excel was uploaded: the need uses the cars held, on the way included, with `need_sold_per_month` (1) as the assumed sales per model. Speed stays unknown, 0.5.

### `stock_template()`

- Input: none.
- Output: an empty `.xlsx` file. The first row holds the stock headers from the fixtures: make and model, year, mileage, colour, fuel, gearbox, price, date bought, date landed, date sold.

### `replace_stock(file_name)`

- Input: the chosen file name.
- Output: the same shape as `stock()`, plus `ok`. The sample build keeps the fixture numbers and only remembers the new name. Names that are not `.xlsx`, `.xls`, or `.csv` return `ok: false` and leave the current file unchanged. The later back end reads the file here. The new file replaces the previous one.

### `listing(url)`

- Input: one banzai24 car address, `https://banzai24.com/<lang>/car/<country>/<id>`.
- Output: `{ "ok": true, "url", "title", "where", "sheet": bool, "sheet_url", "fields": [{ "name", "value" }], "photos": [url] }`. The page is read with the saved login. A bad address, a missing login, a removed car, or no answer returns `{ "ok": false, "error" }` with `bad_link`, `signed_out`, `removed` or `unreachable`. The Full check uses this same reading.

## Calls used by Login

This part is real, not sample data. The code is in `web/login.py`. banzai24 wants a fresh captcha for every code, so the code is requested from its own page in a visible window. The app types the phone there. The first reply can ask how the code should be sent. The window stays open until the owner chooses, and it closes when banzai24 confirms that a code was sent.

All four calls return `{ "logged_in": bool, "phone", "phone_masked", "connected_until", "step", "error", "detail" }`. `step` is `phone`, `window` or `code`. `connected_until` is in Unix seconds, or null. `error` is empty or the ending of a `login_err_` label. `detail` is banzai24's own message.

- `login_status()`: the current state. The page asks for it while the window is open.
- `login_start(phone)`: remembers the phone in `web/settings.json` and opens the window. Eight digits without a country code count as +357.
- `login_code(code)`: checks the WhatsApp code and saves the token in `banzai_token.json`, which `bot.py` also reads.
- `login_cancel()`: closes the window and drops the request.

A saved token is replaced only when a new one arrives. It lasts 7 days and banzai24 gives no refresh token, so the owner signs in again after that. Without a valid token every page shows Login. With a valid token, `/login` goes to Search.

## Calls used by Settings

### `settings()`

- Input: none.
- Output: `{ "sample": bool, "logged_in": bool, "phone_masked", "connected_until", "ai_provider", "ai_model", "ai_providers": [{ "name", "models": [string] }], "ai_key_masked", "ai_ok": bool, "prompts": {sheet, full, plan} }`. Provider and model are chosen from `ai_providers`. The key is always masked. Only the plan prompt has designed text. The other two prompts start empty. Saved prompt edits live in `web/settings.json` on this machine. The raw key is stored in `.env` as `ANTHROPIC_API_KEY` and is never returned. `logged_in`, `phone_masked` and `connected_until` are real and come from the saved banzai24 token.

### `save_ai(provider, model, key)`

- Input: provider, model, and key text from the form.
- Output: the same shape as `settings()`, plus `ok`. Provider and model must come from `ai_providers`. An unknown provider keeps the current pair. A model that is not on that provider becomes the first model of the chosen provider. A new key is written to `.env` as `ANTHROPIC_API_KEY`. The file is created with owner-only permissions if it is missing. Saving the masked form leaves the stored key unchanged. The raw key is not written to `web/settings.json`.

### `test_ai()`

- Input: none.
- Output: the same shape as `settings()`, plus `ok` and `error`. This makes one small call with the saved provider, model, and key. Success sets `ok` true. A refused call returns the provider's error message. The key is not included.

### `logout()`

- Input: none.
- Output: the same shape as `settings()`, plus `ok`. Deletes the saved token from this machine.

### `save_prompt(prompt_id, text)`

- Input: one of `sheet`, `full`, `plan`, and the prompt text.
- Output: the same shape as `settings()`, plus `ok`. An unknown id returns `ok: false`.

### `reset_prompt(prompt_id)`

- Input: a prompt id.
- Output: the same shape as `settings()`, plus `ok`. The prompt returns to its fixture default.

### `costs()`

- Input: none.
- Output: `{ "sample": bool, "yen_per_eur", "auction_fee_yen", "agent_fee_yen", "inland_yen", "freight_eur", "insurance_pct", "duty_pct", "vat_pct", "registration_eur", "preparation_eur", "min_profit_pct" }`. Sample values come from the fixtures. Saved values from `web/settings.json` replace them.

### `save_costs(values)`

- Input: the eleven cost fields.
- Output: the same shape as `costs()`, plus `ok`. The values persist with the other settings. A field that is not a number keeps the current value, and `kept` lists those field names.
- Numbers as text: a comma is the decimal separator, and a dot before each group of exactly three digits marks thousands, so `1.500` is 1500. One dot with one or two digits after it and no comma is a decimal point, so `5.5` and `5,5` are the same. The form shows decimals with a comma.

## HTTP used by the browser

The page does not read the fixtures file itself.

When there is no valid saved token, every `/api/` call except `/api/labels` and the login calls returns HTTP 401 and `{ "ok": false, "error": "signed_out" }`. An expired token counts as no token. The login calls are `GET /api/login`, `POST /api/login`, `POST /api/login/code` and `POST /api/login/cancel`. Page addresses still return the app shell. The browser then shows Login.

`web/banzai.py` downloads one `https://banzai24.com/` page. Any other host is refused and no request is made. A saved token is sent as the `__uid` cookie.

- `GET /api/labels?lang=el` → `labels(lang)`
- `GET /api/stock-line` → `stock_line()`
- `GET /api/stock` → `stock()`
- `GET /api/stock-template` → `stock_template()`
- `GET /api/cars` → `cars_form()`
- `GET /api/ranking` → `ranking()`
- `GET /api/plan?budget=` → `buying_plan(budget)`
- `GET /api/costs` → `costs()`
- `GET /api/favourites` → `favourites()`
- `GET /api/report?id=` or `GET /api/report?url=` → `report(car_id)`
- `GET /api/listing?url=` → `listing(url)`
- `GET /api/photo?url=` → one banzai24 car photo or auction sheet image, read with the saved login. Any other host is refused.
- `GET /api/login` → `login_status()`
- `GET /api/settings` → `settings()`
- `POST /api/search-url` → `{ "url": search_url(form) }`
- `POST /api/find` → `find_cars(url)` or `find_cars(urls)`. The body may also send the form and the search list that produced those addresses.
- `POST /api/search/clear` → `clear_search()`
- `POST /api/lot-url` → `{ "ok", "error", "url" }`. From `open_link(url)`. `url` is the car page address: a `/car/share/<share id>` link is read once, signed in, and answered with the address of its car. `error` is `wrong_site`, `not_car`, or empty. A share link can also give `removed`, `unreachable` or `signed_out`.
- `POST /api/favourites` → `add_favourite(id)`
- `POST /api/favourites/remove` → `remove_favourite(id)`
- `GET /api/basket` → `basket()`
- `POST /api/basket` → `add_to_basket(id)`, and `/remove`, `/clear`, `/top`, `/favourites` under the same path
- `POST /api/report` → `request_report(id)`
- `POST /api/stock/site` → `read_site_stock()`
- `POST /api/stock` → `replace_stock(file_name)`
- `POST /api/login` → `login_start(phone)`
- `POST /api/login/code` → `login_code(code)`
- `POST /api/login/cancel` → `login_cancel()`
- `POST /api/settings` → `save_ai(provider, model, key)`
- `POST /api/settings/test` → `test_ai()`
- `POST /api/settings/logout` → `logout()`
- `POST /api/settings/prompt` → `save_prompt(id, text)`
- `POST /api/settings/prompt/reset` → `reset_prompt(id)`
- `POST /api/plan` → `buying_plan(budget)`
- `POST /api/costs` → `save_costs(values)`
