# Pricing

Purpose: Describe the Pricing app ("Margins and price suggestions"): margins, cost change alerts, how sales react to price, and price suggestions inside the owner's rules.

## What it does

Pricing shows how much the store earns on each product and category, warns when a supplier cost goes up, measures how sales react to price (elasticity), and suggests new prices. The owner accepts or rejects each suggestion and exports the accepted prices as a file.

**Retailyst never changes prices in the POS.** It only suggests, records the owner's decision and exports a file. The store loads that file into its POS by hand.

## Who uses it

| Role | Uses it to |
|------|------------|
| Store admin | Set the price rules, accept or reject suggestions, export accepted prices, start a run. |
| Staff with "can approve" | Accept or reject suggestions and export (the permission is set per user). |
| Other staff | Look at margins, cost alerts, price sensitivity and suggestions. |

Pricing works for the whole store: one price for a product in all branches. There is no branch filter.

## Screens

| Tab | Shows | Feature switch |
|-----|-------|----------------|
| Overview | Average margin, products below the minimum margin, open cost alerts, suggestions waiting, last run, **Run pricing now**, recent runs | (app) |
| Margins | Margin per category (bar chart) and per product (table, last 90 days); low margins in amber, below cost in red; filters and pages | `pricing.margin_view` |
| Cost alerts | Products whose cost went up: old and new cost, change, price now and the price that keeps the margin; **Mark as done** | `pricing.cost_alerts` |
| Price suggestions | Price now vs suggested price, the reason, expected effect (units and profit per week), elasticity with "Own data" or "Category average"; accept / reject, select many, export CSV or Excel; click a product for its price-vs-sales chart | `pricing.suggestions` |
| Price vs sales | Pick a product: weekly price and units sold (charts), elasticity, R², weeks used; table of all elasticities | `pricing.price_sensitivity` |
| Price rules and tax | Minimum margin, max change, rounding, max price per product (Store Admin edits, others read); the store's tax mode (read-only, changed in Settings) | `pricing.suggestions` |

A tab is hidden when its feature is switched off for the store (the API answers 403). Loading, empty ("Upload sales and products with cost prices first"), not-enough-data and error states are shown on every page.

## How it works

1. **Data:** sales lines (quantity, shelf price, line discount) and product cost prices from core. Refund bills and lines with quantity 0 or less are left out. A product's cost changes are kept in `cost_history` (every product upload with a new cost adds a row).
2. **Tax:** when the store's prices include tax (`tax_mode = inclusive`), the net price is price ÷ 1.18 (one 18% GST rate, `GST_RATE` in `backend/margins.py`). When prices do not include tax, the price is used as it is.
3. **Margins** (on read, last 90 days of data): margin % = (net sales − units × cost) ÷ net sales. Low = below the owner's minimum margin; negative = below cost.
4. **Cost alerts:** latest cost vs the one before it (from `cost_history`). An increase of 0.5% or more makes one alert. Price to keep the margin % = new cost ÷ (1 − old margin %), plus tax = price now × new cost ÷ old cost.
5. **Elasticity:** one point per product and week (7-day blocks back from the last sales day, up to 104 weeks): units sold and average shelf price. OLS (statsmodels) of log(units) on log(price), plus a promo flag when some weeks were mostly sold with a discount, plus month dummies when the product has 56+ weeks of history. Needs 8+ weeks and 4+ different prices; otherwise the product gets its category's median elasticity ("Category average").
6. **Suggestion:** elastic (b < −1): profit-best price = cost × b ÷ (1 + b) (net, then tax added back). Inelastic (−1 ≤ b < 0): +3%. b ≥ 0: none. Then the rules in this order: max change, minimum margin, max price, rounding. If no price meets every rule, there is no suggestion ("rule conflict"). Changes under 1% and changes that would lower profit (unless needed for the minimum margin) are left out.
7. **Expected effect:** new weekly units = units × (new price ÷ old price)^b, using the average of the last 8 weeks; profit change per week without tax.
8. **Runs:** **Run pricing now**, or every hour for stores whose sales are new (stale flag, ADR 0014). One run at a time per store; the last 3 runs are kept. A new run replaces suggestions nobody decided on; accepted and exported ones stay.
9. **Export:** accepted prices (SKU, product, old price, new price) as CSV or Excel. Exported prices are marked "exported" and cannot change any more.

Details and reasons: ADR [0017](../../docs/decisions/0017-pricing-suggestions.md) and [decisions.md](decisions.md).

## Owner rules

| Rule | Default | Meaning |
|------|---------|---------|
| Minimum margin | 10% | The new price keeps at least this margin on the net price |
| Max change | 10% | The new price stays within ± this % of the current price |
| Max price | none | Optional per product |
| Rounding | none | `end_9` (…9), `nearest_5`, `nearest_10`; never breaks the rules above |

## Data it needs

- Sales with price per line, at least 8 weeks.
- Products with cost prices (margins and suggestions skip products without a cost).
- Some products whose price changed at least 4 times (a few per category), so elasticity can be measured.
- For cost alerts: two product uploads with different costs for the same product.

## Code

| Part | File |
|------|------|
| Tables | `backend/models.py` (migration `core/migrations/versions/0009_pricing.py`) |
| Reading sales (totals, current price, weekly points) | `backend/sales.py` |
| Tax and margins | `backend/margins.py` |
| Cost change alerts | `backend/costs.py` |
| Elasticity (log-log OLS, category fallback) | `backend/elasticity.py` |
| Rules, rounding, rule check | `backend/rules.py` |
| Suggested price and expected effect | `backend/suggest.py` |
| Runs (one at a time, last 3 kept) | `backend/service.py` |
| Hourly job | `backend/jobs.py` |
| Demo step for `tools/setup_demo.py` | `backend/demo.py` |
| Read-only tools for the AI Assistant | `backend/tools.py` |
| API | `backend/router.py`, read helpers `backend/views.py` |
| Screens | `frontend/` |
| Evaluation | `ml/eval/pricing_eval.py` → [results.md](results.md) |

## Phase

Built in Phase 5 (planned 25–31 Jan 2027; built early, Dec 2026).

## Other docs

- [decisions.md](decisions.md) – choices made for this app
- [criteria.md](criteria.md) – when it is done and how it is measured
- [api.md](api.md) – endpoints
- [results.md](results.md) – evaluation numbers
- [integrations.md](integrations.md) – external services
