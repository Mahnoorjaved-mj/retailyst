import { AppPlaceholder } from "@shared/components/AppPlaceholder";

import { pricingApp } from "../routes";

const PLANNED_FEATURES = [
  "Margin view",
  "Cost change alerts",
  "Price sensitivity",
  "Price suggestions within owner rules",
  "Approval list and export",
];

export default function PricingHomePage() {
  return (
    <AppPlaceholder
      app={pricingApp}
      plannedFeatures={PLANNED_FEATURES}
      phase="Phase 5 (25 - 31 Jan 2027)"
    />
  );
}
