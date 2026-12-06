# Assortment Criteria

Purpose: Define when the Assortment app is done and how we measure it.

## Phase 1 – Done when

- [ ] `GET /api/v1/assortment/ping` returns `{app: "assortment", status: "ok"}` for a logged-in user.
- [ ] The same route returns 401 without a token.
- [ ] A placeholder page is reachable from the main layout.

## Phase 3 – Done when

- [ ] The existing Assortment dashboard is moved into `apps/assortment/`.
- [ ] It uses core login and takes the store ID from the token.
- [ ] FP-Growth finds frequent item sets from uploaded bills.
- [ ] Apriori baseline runs on the same data.
- [ ] Bundles, recommendations and shelf suggestions are shown in the dashboard.
- [ ] Branch comparison and seasonal view work.
- [ ] The app is hidden when it is turned off for a store.
- [ ] Tests cover the main routes and a small known dataset.
- [ ] HitRate@5 is measured and reported.

## Evaluation targets

| Metric | Target | How measured |
|--------|--------|--------------|
| HitRate@5 | Better than the most-popular-items baseline | Hide one item from test bills; check if it appears in the top 5 suggestions. Time-based split (train on older bills, test on newer). |
| FP-Growth vs Apriori | Same rules, FP-Growth faster | Run both on the same data and compare rules and time. |
| Cross-store leaks | 0 | Tests with two stores. |
