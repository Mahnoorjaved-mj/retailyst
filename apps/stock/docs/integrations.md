# Stock Integrations

Purpose: List the external services the Stock app uses.

## Services

None.

The app reads sales and stock data from the shared PostgreSQL database, which core sets up. See [core integrations](../../../core/docs/integrations.md).

All forecasting (seasonal naive, ETS, LightGBM) runs in our own Python code with open-source libraries. No data leaves the system.

If this changes, update this file, the root [INTEGRATIONS.md](../../../INTEGRATIONS.md) and `.env.example`.
