# Assortment Integrations

Purpose: List the external services the Assortment app uses.

## Services

None.

The app reads sales data from the shared PostgreSQL database, which core sets up. See [core integrations](../../../core/docs/integrations.md).

All calculations (FP-Growth, Apriori) run in our own Python code with open-source libraries. No data leaves the system.

If this changes, update this file, the root [INTEGRATIONS.md](../../../INTEGRATIONS.md) and `.env.example`.
