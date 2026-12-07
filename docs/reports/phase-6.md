# Phase 6 report – FYP-1 readiness

Purpose: short report on the FYP-1 readiness work: security fixes, demo, screenshots, report material and the final checks.

Planned: 1 – 12 Feb 2027. Finished early: 7 Dec 2026.

## What was done

| Part                | What                                                                                                                                                                                                                                                                                                                                                                                 |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 6.1 Demo script     | [docs/fyp1/demo-script.md](../fyp1/demo-script.md): a 10-minute click-by-click demo with what to say, checks before the demo and what to do if something fails                                                                                                                                                                                                                       |
| 6.2 Demo setup      | `tools/setup_demo.py` resets "Al-Noor Mart" with a database cascade delete, uploads the demo files and runs Assortment, Stock and Pricing                                                                                                                                                                                                                                            |
| 6.3 Security        | Refresh tokens stored as SHA-256 and rotated on every use, reuse detection (10-second grace for two tabs), real logout, login rate limit (5 per email, 30 per IP in 15 minutes), upload files kept 7 days for **Retry** after a restart, stuck uploads and webhook events marked failed at startup, a test that every route needs a login unless it is on the public list (ADR 0018) |
| 6.4 Screenshots     | `tools/screenshots.py` (Playwright with the installed Chrome) saves 17 screens to `docs/screenshots/`; shown in the README and [docs/fyp1/screenshots.md](../fyp1/screenshots.md)                                                                                                                                                                                                    |
| 6.5 Report material | [docs/fyp1/](../fyp1/): summary, implementation, results, testing, screenshots, demo script, FYP-2 plan; also as `docs/pdf/Retailyst-FYP1-Report.pdf`                                                                                                                                                                                                                                |
| Quality fixes       | Big uploads refresh the table statistics (`ANALYZE`): the first Stock run after the demo upload went from 47 minutes to 135 s, and the whole demo setup from 49.5 to 4.4 minutes. Home page counts every price suggestion (was capped at 100). Branch comparison sorted by branch code (a test failed on random branch order)                                                        |

## Final checks (7 Dec 2026)

| Check                                                  | Result                                                                                                                                                                               |
| ------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Backend tests on Neon (all apps and security together) | **257 passed** (44 minutes)                                                                                                                                                          |
| Frontend                                               | Vitest 37 passed; ESLint, Prettier, typecheck and build pass                                                                                                                         |
| Ruff                                                   | check and format pass                                                                                                                                                                |
| PDFs                                                   | 9 PDFs (about 250 pages), build check passes                                                                                                                                                |
| CI (GitHub Actions)                                    | Green on the latest commits. One earlier run (Pricing screens) failed on a test that depended on random branch order; fixed by sorting branches by code                              |
| Neon main database                                     | Migration 0011 (head)                                                                                                                                                                |
| Final demo run (`setup_demo.py`, empty store)          | 4.4 minutes: uploads 93 s (167,162 sales loaded, 12 rejected), Assortment 14 s (47 rules), Stock 135 s (21 to reorder, 20 running out, 54 dead stock), Pricing 7 s (201 suggestions) |

## Open questions

- The AI Assistant needs a free Gemini or Groq key before the demo; its 25-question evaluation has not run (PROGRESS.md question 14).
- An access token keeps working for up to 15 minutes after logout or a password reset; only the refresh is stopped (ADR 0018).
- Anyone who knows an email can lock it for 15 minutes with wrong passwords (ADR 0018).
- Neon in us-east-2 is slow from Pakistan (question 12).
