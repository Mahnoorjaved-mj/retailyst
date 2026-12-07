# FYP-1 demo script (10 minutes)

Purpose: a click-by-click demo of Retailyst for the FYP-1 evaluation, with what to say at each step.

Demo store: **Al-Noor Mart** (branches Gulshan BR01, DHA BR02, Saddar BR03), made by `tools/setup_demo.py`.

## Before the demo (15 minutes before)

| Check                                      | How                                                                                                                                                         |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Wake the database                          | Open the Neon console or run `python -c "from core.backend.database import engine; engine.connect()"`. The first query after a pause can take a few seconds |
| Fresh demo data (optional, the day before) | `python tools/make_demo_data.py` then `python tools/setup_demo.py` (prints the logins)                                                                      |
| Start the backend                          | Terminal 1: `.\.venv\Scripts\Activate.ps1` then `uvicorn core.backend.main:app` (one worker)                                                                |
| Start the frontend                         | Terminal 2: `npm run dev` → http://localhost:5173                                                                                                           |
| POS key ready                              | As Store Admin: **Settings > POS webhook**. If there is no key, click **Create key** and keep the Key ID and Secret in a text file                          |
| Simulator command ready                    | Terminal 3: `python tools/pos_simulator.py --store-key-id <key id> --secret <secret> --count 30 --rate 30 --duplicate 2 --bad 1`                            |
| AI Assistant key                           | `GEMINI_API_KEY` or `GROQ_API_KEY` in `.env` (see INTEGRATIONS.md). Without a key the chat shows "not set up"                                               |
| Browser                                    | Two windows: one normal, one private (for the second user). Zoom 100%                                                                                       |
| Files                                      | `ml/data/demo/sales.csv` (to show an upload) and a small bad file, for example the first 200 lines plus the planted bad rows                                |

## The demo

| #   | Time | Click                                                                                                                                                                     | Say                                                                                                                                                                                           |
| --- | ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | 0:00 | Log in as **Super Admin** (`SUPER_ADMIN_EMAIL`)                                                                                                                           | "Retailyst is one platform for many stores. I am our team's Super Admin."                                                                                                                     |
| 2   | 0:30 | **Admin > Stores > Create store** "Demo Bakery", PK, PKR. Open it, tab **Apps and features**, turn **Pricing** off and on                                                 | "Each store gets its own apps and features. The store ID always comes from the login, never from the request."                                                                                |
| 3   | 1:30 | Log out. Log in as the **Store Admin** of Al-Noor Mart. **Settings > Users > Invite user**, role Staff. Then **Edit access**: Stock + Assortment, branch **Gulshan** only | "A store owner gives each person only the apps and branches they need."                                                                                                                       |
| 4   | 2:30 | **Data > Upload data**: kind Sales, choose the small file, check the mapping, **Start upload**. Show the report and **Download rejected rows**                            | "Every bad row is rejected with a reason: unknown branch, date in the future, negative price. Bills already loaded are skipped."                                                              |
| 5   | 3:30 | **Settings > POS webhook** (shows the key). Run the simulator in terminal 3. Refresh: **Connected**, last sale just now, problems list                                    | "Live sales come from the POS, signed with HMAC. Repeated bills are saved once."                                                                                                              |
| 6   | 4:30 | **Assortment** overview → **Run analysis now** → **Bought together** (Strong), **Shelf suggestions**, **Branch comparison**                                               | "FP-Growth finds products bought together. On our demo data it beats a most-popular baseline by 34% on HitRate@5."                                                                            |
| 7   | 5:30 | **Stock** overview → **Reorder list** (reasons), **Alerts**, **Dead stock**, **Forecast** for a fast item                                                                 | "LightGBM forecasts each product and branch; its error (WAPE) is 19% lower than the seasonal naive baseline. The reorder quantity is forecast during delivery plus safety stock minus stock." |
| 8   | 6:45 | **Pricing** overview → **Cost alerts** → **Price suggestions**: accept two, **Export** CSV                                                                                | "Suggestions never break the owner's rules (0 violations in 10,323 checks). Retailyst never changes prices in the POS: the owner exports approved prices."                                    |
| 9   | 7:45 | **AI Assistant**: ask the 3 prepared questions (below)                                                                                                                    | "The model only chooses our read-only tools. All numbers come from our code."                                                                                                                 |
| 10  | 8:45 | **Home**: key numbers and today's actions; click an action                                                                                                                | "The home page collects today's top actions from all apps."                                                                                                                                   |
| 11  | 9:15 | Private window: log in as the **branch manager** (Gulshan only). Open Stock: only Gulshan rows; the branch picker has one branch                                          | "Access is checked on every request, also for branches."                                                                                                                                      |

### Prepared AI Assistant questions

1. "What were my sales last week compared with the week before?"
2. "Which items should I reorder in Gulshan?"
3. "What do customers usually buy with tea?"

## If something fails

| Problem                                                  | What to do                                                                                                  |
| -------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Page loads slowly or `/health` says the database is down | Neon was asleep: wait 5–10 seconds and refresh                                                              |
| Login says "Too many failed logins"                      | Wait the minutes shown, or use the other demo user                                                          |
| Simulator: "Cannot reach"                                | Backend not running or wrong `--url`                                                                        |
| Simulator: 401                                           | Key was rotated: copy the new Key ID and Secret from **Settings > POS webhook**                             |
| An app says "No analysis yet"                            | Click **Run analysis now** / **Run forecast now** / **Run pricing now** and wait (Stock: about 2–3 minutes) |
| AI Assistant says "not set up" or "busy"                 | Show the prepared answers from `assistant_app/docs/results.md` and explain the free-tier limit              |
| Anything else                                            | Restart the backend; uploads stuck in "processing" are marked failed and can be retried                     |
