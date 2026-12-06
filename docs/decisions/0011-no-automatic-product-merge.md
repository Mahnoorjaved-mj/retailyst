# 0011 – No automatic product merge

Date: 2026-12-06
Status: Accepted

## Context

POS files often write the same product in different ways ("Coca Cola 1.5L" and "Coca-Cola 1.5L"), sometimes with different SKUs. Duplicates split sales and hurt every app. But some names look alike and are different products ("Milk Pak 1L" and "Milk Pak 250ml").

## Decision

- After each upload, compare product names **inside the same category** with RapidFuzz `token_sort_ratio` on cleaned names (lower case, symbols removed, single spaces).
- Pairs scoring **90 or more** become suggestions (`product_match_suggestions`, status `new`).
- **We never merge by ourselves.** A user with the upload permission reviews each pair: merge (choose which product to keep) or reject.
- On merge: bill lines, stock rows and cost history move to the kept product. The other product is set inactive with `merged_into_id`, so later uploads that use its old SKU or name land on the kept product. The action is written to the audit log.
- A rejected pair is not suggested again.

## Why

- A wrong merge mixes sales of two products. That is worse than a missed duplicate, and hard to undo.
- Comparing only inside a category avoids many false matches and keeps the work small.
- On the demo data the threshold finds all 10 planted variants with no false matches. The closest wrong pairs score about 87.

## Consequences

- Someone must review suggestions after big uploads.
- Variants in different categories are not found. To be reviewed with real store data in the pilot (FYP-2).
- Merges cannot be undone from the UI in V1.
