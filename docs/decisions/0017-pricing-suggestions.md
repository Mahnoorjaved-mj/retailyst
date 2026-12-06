# 0017 – Pricing suggestions: elasticity, rules, tax and no POS changes

Date: 2026-12-07
Status: Accepted

## Context

The Pricing app suggests new prices. Small stores have few price changes per product, prices that usually include sales tax, and owners who will only trust suggestions that respect their own limits. A wrong price that reaches the till costs money and customers.

## Decision

**Never touch POS prices.** Retailyst only suggests prices, records the owner's decision (accept or reject) and exports accepted prices as a CSV or Excel file (SKU, product, old price, new price). The store loads the file into its POS. No code writes to a POS.

**Elasticity.** One point per product and week (7-day blocks counted back from the last sales day, up to 104 weeks): units sold and average shelf price. OLS (statsmodels) of log(units) on log(price), with a promo flag (most units of the week sold with a line discount) when some weeks are promo weeks, and month dummies only when the product has 56+ weeks of history. The slope is the elasticity; we save it with R² and the number of weeks.

**Category fallback.** A product needs 8+ weeks with sales and 4+ different prices (1% apart). Otherwise it gets the median elasticity of the products in its category that have their own estimate ("Category average" in the screens). If no product in the category has one, there is no suggestion.

**Suggested price** (worked out on net prices, tax added back): elastic (b < −1): the profit-best price cost × b ÷ (1 + b); inelastic (−1 ≤ b < 0): +3%; b ≥ 0: none.

**Rule order.** 1. max change % from the current price, 2. minimum margin % on the net price, 3. max price per product, 4. rounding (none, ends in 9, nearest 5, nearest 10). We first work out the range of prices that meets rules 1–3. If it is empty, there is no suggestion (counted as a rule conflict). Rounding picks the nearest rounded price; if that is outside the range, it steps to the nearest rounded price inside it; if none fits, there is no suggestion. All checks run in whole paisa so the saved 2-decimal price meets every rule.

**Tax.** When the store's prices include tax, net price = price ÷ (1 + 18%) (one GST rate, `GST_RATE`); otherwise the price is used as it is. The price that keeps the margin after a cost rise is new cost ÷ (1 − old margin %), plus tax, which equals price × new cost ÷ old cost.

**Filters.** Changes under 1% are not suggested, and neither are changes that lower the expected profit (unless the minimum margin needs them).

## Why

- Owners stay in control, and nothing can go wrong at the till by itself.
- Log-log OLS is simple to explain ("1% higher price, about b% fewer units") and works with a few price changes.
- Month dummies with less than a year of data take the place of price steps. On the demo data they doubled the hold-out error (7.96 vs 5.09 percentage points) and the error of the slope (0.461 vs 0.259).
- The median keeps one odd product from moving the whole category.
- "No suggestion" is better than a suggestion that breaks a rule; the product still shows in Margins and Cost alerts. The evaluation checks 10,323 suggestions under 72 rule sets: 0 break a rule.
- Other options: a full demand model with cross-price effects (needs much more data), or Bayesian pooling across products (harder to explain). Both can come later.

## Consequences

- Products whose margin problem needs a bigger step than the max change get no suggestion; owners see them as low margins and cost alerts.
- One GST rate is a simplification (open question in `pricing_app/docs/decisions.md`).
- Seasonality is only modelled for products with more than a year of history.
- Real stores will see larger errors than the synthetic demo data; we rerun the evaluation on dunnhumby The Complete Journey when it is downloaded.
