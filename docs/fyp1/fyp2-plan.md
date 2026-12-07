# FYP-2 plan

Purpose: the work planned for FYP-2 (February to July 2027), taken from `docs/roadmap.md`, the open questions in `PROGRESS.md`, the ADRs and the app docs. Only items the repo docs mention or clearly imply are listed.

## Roadmap

Source: `docs/roadmap.md`.

| Work                       | Goal                                                            | Status  |
| -------------------------- | --------------------------------------------------------------- | ------- |
| AI explain and daily brief | Assistant explains changes and sends a daily summary            | Planned |
| WhatsApp                   | Daily brief and alerts on WhatsApp (Meta Cloud API test number) | Planned |
| Testing                    | More tests, load checks, bug fixes                              | Planned |
| Pilot                      | Run with a real store                                           | Planned |
| Thesis                     | Final write-up                                                  | Planned |
| Deployment                 | Free hosting, July 2027                                         | Planned |

## 1. AI Assistant features

Sources: `assistant_app/docs/README.md`, `assistant_app/docs/criteria.md`, `assistant_app/docs/decisions.md`, ADR 0019.

| Item                     | What is planned                                                                           | Notes                                                                                                  |
| ------------------------ | ----------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| "Explain why" tool       | Explain changes in sales or margins ("why did sales drop")                                | Phase 5 is web only, with no "explain why" (`assistant_app/docs/decisions.md`)                         |
| Daily brief and alerts   | A daily summary for the owner                                                             | Feature key `assistant.daily_brief` exists but is off. Time and content: to be decided in FYP-2        |
| WhatsApp delivery        | Daily brief sent on WhatsApp to a test number                                             | Feature key `assistant.whatsapp` exists but is off. Staff permission `can_use_whatsapp` already exists |
| Real-provider evaluation | Run the 25-question test set on Gemini and Groq; target at least 85% correct per provider | Not run in FYP-1: no API keys (`assistant_app/docs/results.md`)                                        |

### WhatsApp setup

Source: `INTEGRATIONS.md`.

- Meta WhatsApp Cloud API with the free test phone number. Env vars: `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`.
- To be decided: a long-lived access token (the temporary one expires after about 24 hours).
- To be decided: how the callback URL is exposed. The webhook needs a public URL.

## 2. Evaluations on public datasets

Source: `ml/README.md` and each app's `docs/criteria.md` and `docs/results.md`. The scripts already support these datasets; they were not downloaded in FYP-1.

| App        | Dataset                          | Script                       | Command (from `ml/README.md`)                                                                   |
| ---------- | -------------------------------- | ---------------------------- | ----------------------------------------------------------------------------------------------- |
| Assortment | Instacart Market Basket Analysis | `ml/eval/assortment_eval.py` | `python ml/eval/assortment_eval.py --max-bills 200000 --min-support 0.001`                      |
| Assortment | UCI Online Retail II             | `ml/eval/assortment_eval.py` | `python ml/eval/assortment_eval.py`                                                             |
| Stock      | M5 Forecasting - Accuracy        | `ml/eval/stock_eval.py`      | `.venv\Scripts\python ml\eval\stock_eval.py --dataset m5 --m5-store CA_1 --m5-category HOBBIES` |
| Pricing    | dunnhumby The Complete Journey   | `ml/eval/pricing_eval.py`    | `python ml/eval/pricing_eval.py --max-products 3000`                                            |

Real data will give larger errors than the synthetic demo data (`pricing_app/docs/criteria.md`, ADR 0017).

## 3. Deployment (July 2027)

Sources: ADR 0007, ADR 0013, ADR 0014, ADR 0018, `INTEGRATIONS.md`, `core/docs/decisions.md`, `PROGRESS.md`.

| Item                          | What must be done                                                                                                                                                                             | Source                             |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------- |
| Free hosting                  | Frontend on Vercel or Netlify, backend on Render or Koyeb, database on Neon. Exact providers to be decided in July 2027                                                                       | ADR 0007, `INTEGRATIONS.md`        |
| httpOnly cookies + CSRF       | Move the refresh token to an httpOnly, `Secure`, `SameSite=Strict` cookie on `/api/v1/auth` and add a CSRF check, when the app runs on one domain                                             | ADR 0018                           |
| Real client IP behind a proxy | Read the real IP from a trusted proxy header (for example `X-Forwarded-For` set by the host), only from the proxy; today the per-IP login limit would count all users together                | ADR 0018, `core/docs/decisions.md` |
| Production settings           | `ENV=production`, real `CORS_ORIGINS`, secrets in the host                                                                                                                                    | `INTEGRATIONS.md`, ADR 0007        |
| Multi-worker scheduling       | The scheduler and the startup clean-up run inside the API, so today the API must run with one worker. With more workers, each would run the jobs: handle it, for example with a database lock | ADR 0014, ADR 0018                 |
| Closer Neon region            | The Neon project is in us-east-2, so every query from Pakistan is slow. Move to a closer region (for example Singapore)                                                                       | `PROGRESS.md` open question 12     |
| Webhook event retention       | Decide whether to delete `webhook_events` older than 90 days                                                                                                                                  | ADR 0013                           |
| Docker                        | May be revisited before deployment (needs a new ADR)                                                                                                                                          | ADR 0005                           |
| Pilot without hosting         | The pilot store setup must plan around local running until deployment                                                                                                                         | ADR 0007                           |

## 4. Pilot with a real store

Questions to check with real store data. Sources: `PROGRESS.md` open questions, ADR 0011, ADR 0016, each app's `docs/decisions.md`.

| Area     | Question                                                                                                                 | Source                          |
| -------- | ------------------------------------------------------------------------------------------------------------------------ | ------------------------------- |
| Data Hub | Do duplicate products happen across categories? Matching only compares names inside the same category                    | `PROGRESS.md` #6, ADR 0011      |
| Data Hub | A 118,000-row sales upload takes about 40 s locally (more on Neon). Use PostgreSQL `COPY` if stores need faster uploads? | `PROGRESS.md` #7, ADR 0009      |
| Data Hub | Undo a product merge                                                                                                     | `core/docs/decisions.md`        |
| Platform | Confirm the defaults: all four apps on for a new store; daily brief and WhatsApp off                                     | `PROGRESS.md` #8                |
| Stock    | Watch run time and memory for stores with many thousands of products                                                     | ADR 0016                        |
| Stock    | Make the dead-stock days a store setting? Use supplier delivery times? (after the pilot)                                 | `stock_app/docs/decisions.md`   |
| Stock    | Add holidays and Ramadan as features once a store has 12+ months of data                                                 | `stock_app/docs/decisions.md`   |
| Pricing  | Tax rate per category or product instead of one 18% GST                                                                  | `pricing_app/docs/decisions.md` |
| Pricing  | Let stores upload their shelf price list? Do pilot stores use different prices per branch?                               | `pricing_app/docs/decisions.md` |
| Pricing  | Use the cost valid on each sale day for margins                                                                          | `pricing_app/docs/decisions.md` |

## 5. Testing

Source: `docs/roadmap.md`, [testing.md](testing.md).

- More tests, load checks and bug fixes.
- The AI Assistant is tested only with a fake provider in FYP-1; the real-provider evaluation is in section 1.

## 6. Team questions to confirm

Source: `PROGRESS.md` open questions.

| #   | Question                                                                                                                                      |
| --- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| 10  | The old Assortment dashboard path was never given, so Assortment was built from scratch. Share it if parts should still be compared or reused |
| 11  | The webhook signs `timestamp.body` and secrets are derived, not stored (stronger than the first plan, ADR 0013). Confirm with the team        |

## 7. Thesis

The final write-up, building on the FYP-1 report files in this folder: [summary](summary.md), [implementation.md](implementation.md), [results.md](results.md) and [testing.md](testing.md).
