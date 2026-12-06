# 0007 – Deploy at the end

Date: 2026-12-06
Status: Accepted

## Context

Free hosting plans have limits (sleep, hours per month, cold starts). Hosting early means time spent on servers instead of features. The FYP demos can run on a laptop.

## Decision

Do not host the system until July 2027. Run it locally for development and demos. Deploy in July 2027 on free hosting:

- Frontend: Vercel or Netlify.
- Backend: Render or Koyeb.
- Database: Neon (already in the cloud).

## Why

- More time for features and evaluation in FYP-1.
- Free hosting limits matter less if we host only at the end.
- CI checks every pull request, so the code stays ready to build.

## Consequences

- Demos and the pilot before July 2027 run from a team laptop.
- Some production work waits: HTTPS cookies for tokens, real CORS origins, secrets in the host.
- The pilot store setup in FYP-2 must plan around local running. To be decided in FYP-2.
- Hosting steps will be added to [INTEGRATIONS.md](../../INTEGRATIONS.md).
