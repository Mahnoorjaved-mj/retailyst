import { AppPlaceholder } from "@shared/components/AppPlaceholder";

import { assistantApp } from "../routes";

const PLANNED_FEATURES = [
  "Answers questions using read-only data tools",
  "Explains changes",
  "Daily brief and alerts",
  "WhatsApp (FYP-2)",
];

export default function AssistantHomePage() {
  return (
    <AppPlaceholder
      app={assistantApp}
      plannedFeatures={PLANNED_FEATURES}
      phase="Phase 5 (25 - 31 Jan 2027)"
    />
  );
}
