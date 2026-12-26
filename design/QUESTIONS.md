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
