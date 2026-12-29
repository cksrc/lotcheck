# Later questions and ideas

Do not answer these here. The later back-end list will include them.

## Local market demand

Saved 26 Dec 2026, from Costas.

Local demand and availability can come from Cyprus listing sites such as Bazaraki and Marketplace:

- how many similar cars are listed
- how many views each listing gets

Those two counts can make a demand to availability ratio.

This is an idea, not a decision. It is not on the Full check today. The designed Full check only has the Cyprus asking-price line, as a fact, under Από άλλες πηγές. The score still uses stock need, sales speed, auction grade, and condition and history.

This sample front end still fetches only `https://banzai24.com/` addresses.

Open for later:

- whether local listing counts and views become a score part, a Full check finding, or both
- which sites, and how a similar car is matched
- how views and listing counts are read, and how often

## Buying plan and costs

Added 26 Dec 2026, from the handoff section "Buying plan, costs and three prompts".

The front end shows sample plan numbers and sample cost fields. Code is meant to compute the score, the cost in Cyprus, the expected sale price, the profit and the highest bid. Those rules are not designed yet.

Open for later:

- how the cost in Cyprus is computed from the eleven cost fields
- how the expected sale price is set
- how profit, the four totals, and the return are computed
- how the highest bid is set from those costs and the minimum profit
- how the budget, in euro, limits the full landed cost of the picks
- what the plan prompt receives in `{{budget}}`, `{{costs}}`, `{{stock_summary}}`, `{{sales_stats}}`, `{{candidates}}` and `{{weights}}`
- whether a saved cost change rebuilds the plan

## Overnight run, 30 Dec 2026

Each line says what the app does now. Costas decides if that stays.

1. **Paint and photos.** The photo trial failed. Should the full check still ask the model about damage in the photos? Now: it still asks, as before. A clean answer about the photos is no evidence about paint.
2. **Paint line on clean cars.** "Το φύλλο δεν γράφει βαφή. Ο βαθμός δεν καλύπτει βαφή. Μόνο το παχύμετρο το επιβεβαιώνει." shows on every car with no repair. `FULL_CHECK.md` asks for it, but the text rule says no sentence that fits every car. Now: it stays.
3. **Budget on the Bids page.** With the "Ανάλυση" button hidden, the budget has no effect until R3. Keep the field or hide it? Now: it stays.
4. **Reading carpin.com.cy.** By a click, or by itself once per day? Now: by a click, at most once per day.
5. **Stock need without sales.** The site writes no sales, so the score assumes one sale per model per month. Is that right? Now: 1.
6. **Excel or site.** When both exist, which one counts? Now: the uploaded Excel.
7. **Two different grades.** The page grade and the sheet grade sometimes differ, for example 3.5 on the page and 4.5 on the sheet. Which one should the quick score use? Now: the page grade, because the sheet is not read at that point.
8. **Small photos.** Some houses, such as JU Saitama, give only 640x480 photos. Should the report say so? Now: it does not.
9. **The two "Δεν γίνεται" checks.** They are the same on every car. The target has them. Now: they stay.
