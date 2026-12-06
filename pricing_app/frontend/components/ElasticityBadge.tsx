import { Badge } from "@shared/index";

import type { ElasticitySource } from "../types";

/** "Own data" when the product's own price changes were measured, else the category average. */
export function ElasticityBadge({ source }: { source: ElasticitySource }) {
  return source === "own" ? (
    <Badge tone="green">Own data</Badge>
  ) : (
    <Badge tone="amber">Category average</Badge>
  );
}
