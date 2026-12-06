import { AppPlaceholder } from "@shared/components/AppPlaceholder";

import { stockApp } from "../routes";

const PLANNED_FEATURES = [
  "Demand forecast per product and branch",
  "Reorder list",
  "Stock-out alerts",
  "Dead stock list",
];

export default function StockHomePage() {
  return (
    <AppPlaceholder
      app={stockApp}
      plannedFeatures={PLANNED_FEATURES}
      phase="Phase 4 (11 - 24 Jan 2027)"
    />
  );
}
