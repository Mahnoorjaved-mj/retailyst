# Pricing Integrations

Purpose: List the external services the Pricing app uses.

## Services

None.

The app reads sales and cost data from the shared PostgreSQL database, which core sets up. See [core integrations](../../../core/docs/integrations.md).

The app does not connect to any POS to change prices. Approved prices are exported as a file and loaded into the POS by the store.

If this changes, update this file, the root [INTEGRATIONS.md](../../../INTEGRATIONS.md) and `.env.example`.
