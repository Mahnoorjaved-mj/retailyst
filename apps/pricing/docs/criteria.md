# Pricing Criteria

Purpose: Define when the Pricing app is done and how we measure it.

## Phase 1 – Done when

- [ ] `GET /api/v1/pricing/ping` returns `{app: "pricing", status: "ok"}` for a logged-in user.
- [ ] The same route returns 401 without a token.
- [ ] A placeholder page is reachable from the main layout.

## Phase 5 – Done when

- [ ] Margin view shows margin per product, category and branch.
- [ ] Cost change alerts list products whose cost changed, with margin impact.
- [ ] Price sensitivity is estimated with log-log regression.
- [ ] Price suggestions are shown with the reason and the rules they follow.
- [ ] Owner can approve or reject each suggestion.
- [ ] Approved prices can be exported.
- [ ] No code path changes POS prices.
- [ ] The app is hidden when it is turned off for a store.
- [ ] Tests check that suggestions never break a rule.

## Evaluation targets

| Metric | Target | How measured |
|--------|--------|--------------|
| Rule breaks | 0 suggestions break an owner rule | Automated tests over all suggestions with many rule sets. |
| R² of log-log model | Reported on held-out data | Time-based split: fit on older data, score on newer data. |
| Automatic POS changes | 0 | Code review; no endpoint writes to the POS. |
| Cross-store leaks | 0 | Tests with two stores. |
