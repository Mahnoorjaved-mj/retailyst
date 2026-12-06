# Stock

Purpose: Describe the Stock app, which forecasts demand and tells the store what to reorder.

## What it does

Stock predicts how much of each product each branch will sell. It uses this forecast to build a reorder list, warn about stock-outs and find dead stock.

## Who uses it

| Role | Uses it to |
|------|------------|
| Store admin | See stock risk across all branches. |
| Staff (purchase or branch manager) | Get the reorder list and act on alerts. |

## Features in FYP scope

| Feature | Description |
|---------|-------------|
| Demand forecast | Daily forecast per product and branch. |
| Reorder list | How much to order now for each product and branch. |
| Stock-out alerts | Products likely to run out before the next delivery. |
| Dead stock | Products that have not sold for a long time. |

## How it works

1. Core provides sales history and stock on hand per product and branch.
2. The app builds daily sales per product and branch.
3. Baselines (seasonal naive and ETS) and the main model (LightGBM) make forecasts.
4. Reorder quantity = forecast over delivery time + safety stock − stock on hand.
5. Products with low cover are flagged as stock-out risks.
6. Products with no sales for a set period are flagged as dead stock.
7. The dashboard shows the reorder list and alerts.

## Data it needs

- Daily sales per product and branch (from Data Hub or POS webhook).
- Stock on hand per product and branch.
- Delivery time (lead time) per supplier or product.
- Optional: prices and promotions, holidays and events.

## Phase

Built in Phase 4 (11–24 Jan 2027). Phase 1 has a placeholder page and `/ping` route only.

## Other docs

- [decisions.md](decisions.md) – choices made for this app
- [criteria.md](criteria.md) – when it is done and how it is measured
- [api.md](api.md) – endpoints
- [integrations.md](integrations.md) – external services
