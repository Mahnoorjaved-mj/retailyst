# 0015 – Assortment storage caps and one run for all modes

Date: 2026-12-07
Status: Accepted

## Context

Mining can produce tens of thousands of rules. The Neon free plan has little storage (see INTEGRATIONS.md), and every store reruns the analysis often (ADR 0014). Users switch between Strong, Medium and All modes many times.

## Decision

- Per run we save at most **5,000 rules** and **1,000 item sets**, best first (lift, then confidence or support).
- We keep only the **last 3 finished runs per store and branch** (older runs are deleted with their rules and item sets).
- Automatic runs mine with the lowest thresholds (mode "All": support 0.5%, confidence 20%, lift 1.0). Strong and Medium are **filters at read time** on the saved rules, so switching modes needs no new run.
- Expert mode with lower thresholds starts its own run.
- Product IDs in rules are stored as text arrays (`antecedent`, `consequent`, `product_ids`).
- Fewer than **500 bills** in the period: the run ends with status `not_enough_data` and no rules.

| Mode | Min support | Min confidence | Min lift |
|------|-------------|----------------|----------|
| Strong | 2% | 50% | 1.5 |
| Medium | 1% | 30% | 1.2 |
| All | 0.5% | 20% | 1.0 |

## Why

- 5,000 rules are far more than anyone reads, and the best rules are kept.
- One mined run serves all three modes, so the screens are fast.
- 500 bills is about one week of a small shop. Fewer bills give rules that are mostly chance.

## Consequences

- Rare pairs (below 0.5% of bills) are not shown unless Expert mode is used.
- On the 6-month demo store (about 49,000 bills, 300 products) a run mines in about 2 seconds and finds 47 rules at the "All" thresholds (see `assortment_app/docs/results.md` and `PROGRESS.md`), far below the caps.
