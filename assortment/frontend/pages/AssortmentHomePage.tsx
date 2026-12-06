import { AppPlaceholder } from "@shared/components/AppPlaceholder";

import { assortmentApp } from "../routes";

const PLANNED_FEATURES = [
  "Products bought together (FP-Growth, Apriori baseline)",
  "Bundle ideas",
  "Recommendations",
  "Shelf suggestions",
  "Branch comparison",
  "Seasonal view",
];

export default function AssortmentHomePage() {
  return (
    <AppPlaceholder
      app={assortmentApp}
      plannedFeatures={PLANNED_FEATURES}
      phase="Phase 3 (28 Dec 2026 - 10 Jan 2027)"
    />
  );
}
