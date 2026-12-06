# Pricing

Purpose: Describe the Pricing app, which shows margins and suggests prices inside the owner's rules.

## What it does

Pricing shows how much the store earns on each product, warns when supplier costs change, measures how sales react to price, and suggests prices. The owner approves or rejects each suggestion. The app never changes POS prices by itself.

## Who uses it

| Role | Uses it to |
|------|------------|
| Store admin | Set pricing rules, approve or reject suggestions, export approved prices. |
| Staff (category manager) | Review margins and cost change alerts. |

## Features in FYP scope

| Feature | Description |
|---------|-------------|
| Margin view | Margin per product, category and branch. |
| Cost change alerts | Products whose cost went up or down, with margin impact. |
| Price sensitivity | How much sales change when price changes (elasticity). |
| Price suggestions | New prices that stay within the owner's rules. |
| Approval list | Owner approves or rejects each suggestion. |
| Export | Download approved prices to load into the POS by hand. |

## How it works

1. Core provides sales with prices, and product costs.
2. The app calculates margins and finds cost changes.
3. Log-log regression estimates price sensitivity per product or category.
4. The owner sets rules (for example minimum margin, maximum change, round prices).
5. The app suggests prices that follow every rule.
6. Suggestions go to the approval list.
7. Approved prices can be exported. The POS is never changed automatically.

## Data it needs

- Sales lines with quantity and selling price, per branch and date.
- Product cost price and its history.
- Owner pricing rules.

## Phase

Built in Phase 5 (25–31 Jan 2027). Phase 1 has a placeholder page and `/ping` route only.

## Other docs

- [decisions.md](decisions.md) – choices made for this app
- [criteria.md](criteria.md) – when it is done and how it is measured
- [api.md](api.md) – endpoints
- [integrations.md](integrations.md) – external services
