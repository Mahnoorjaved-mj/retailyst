# Phase 3 report – POS webhook and Assortment app

Purpose: short report on what Phase 3 built, how to demo it, the numbers and the open questions.

Planned: 28 Dec 2026 – 10 Jan 2027. Finished early: 7 Dec 2026.

## What was built

| Part | What |
|------|------|
| POS webhook | `POST /api/v1/ingest/sales`, HMAC-SHA256 over timestamp and body, 5-minute replay window, one key per store with **Rotate key**, raw requests saved in `webhook_events`, answered with 202 and loaded in the background, `200 {"duplicate": true}` for repeats, 1 MB limit, 120 requests per minute per store, retry for failed events, **Send test sale** (ADR 0013) |
| POS settings page | Connected / waiting, last sale received, requests today, problems with reasons, rotate key, test sale |
| Store guide | `core/docs/pos-webhook.md` with the JSON format, Python and JavaScript signing examples, reply codes and troubleshooting |
| POS simulator | `tools/pos_simulator.py` (`--store-key-id`, `--secret`, `--url`, `--rate`, `--count`, `--branch`, `--bad`, `--duplicate`) |
| Reruns | `store_app_state` stale flags; APScheduler inside the API: Assortment every 15 minutes for stale stores, waiting webhook events every minute (ADR 0014) |
| Assortment | Baskets, FP-Growth (Apriori baseline), rules, Strong / Medium / All / Expert, recommendations, bundles, shelf suggestions, branch comparison, seasonal view, CSV and Excel export, tools for the AI Assistant, storage caps (ADR 0015) |
| Screens | 7 Assortment tabs with branch picker, bar and line charts; app taglines in the sidebar and headers |
| Evaluation | `ml/eval/assortment_eval.py`, results in `model_runs` and `assortment_app/docs/results.md` |
| Demo | `tools/setup_demo.py` (Al-Noor Mart), 6-month demo data |

The old Assortment dashboard was not available (no path or link), so the app was built from scratch.

## How to demo it (Windows)

```powershell
python tools/make_demo_data.py
python tools/setup_demo.py                  # Al-Noor Mart + uploads + Assortment run
uvicorn core.backend.main:app --reload       # terminal 1
npm run dev                                  # terminal 2
```

1. Log in as the Store Admin printed by `setup_demo.py`. Open **Assortment**: overview, bought together, recommendations, bundles, shelf, branches, seasonal.
2. **Settings > POS webhook > Create key**. Copy the Key ID and Secret.
3. `python tools/pos_simulator.py --store-key-id <key id> --secret <secret> --count 60 --rate 60 --duplicate 3 --bad 2`
4. The settings page shows **Connected**, the last sale and 2 problems. The Assortment overview shows "New sales since the last run". Click **Run analysis now** (or wait for the 15-minute job): the bills analysed go up.

## Numbers (Neon, 7 Dec 2026)

| Measure | Result |
|---------|--------|
| Demo sales upload | 167,174 rows: 167,162 loaded, 12 rejected (10 planted bad rows + 2 duplicate lines); 49,265 bills |
| First Assortment run | 49,019 bills (refunds left out), 112 products, 47 rules, 2.0 s mining |
| POS simulator, 1 minute | 60 bills sent: 60 accepted (202), 3 resent bills answered `duplicate: true`, 2 bad bills rejected with reasons |
| Rerun after the simulator | 49,077 bills (+58), 1.3 s; stale flag set before, cleared after |
| Evaluation (6-month demo data) | HitRate@5: FP-Growth rules 0.228, + popular fill-in 0.263, most-popular baseline 0.170 (target "better than baseline": met, +34%) |
| FP-Growth vs Apriori | 1.38 s vs 5.91 s, same 171 item sets |
| Tests | See `PROGRESS.md` (backend on the Neon test database, frontend Vitest) |

## Open questions

- The webhook signature covers `timestamp.body`, not only the body as first written in the plan: signing the timestamp is what makes the 5-minute replay rule work (ADR 0013).
- Key secrets are derived from `WEBHOOK_SIGNING_SECRET` and never stored (not even as a hash): a hash cannot be used to check an HMAC.
- The scheduler runs inside the API process: run one worker only (ADR 0014).
- Instacart and Online Retail II are not downloaded; the evaluation used the demo data (steps in `ml/README.md`).
- Neon is in us-east-2: from Pakistan each database round trip is slow (a 60-bill simulator minute took about 6 minutes of wall time, and the full test suite is slow). A closer region (e.g. Singapore) would help.
