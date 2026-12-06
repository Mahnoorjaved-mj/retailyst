import type { ReactNode } from "react";

import { Card } from "@shared/index";

/** One number with its label, for the overview row. */
export function StatCard({
  label,
  value,
  extra,
}: {
  label: string;
  value: string;
  extra?: ReactNode;
}) {
  return (
    <Card>
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-slate-900">{value}</p>
      {extra && <div className="mt-2 text-sm text-slate-600">{extra}</div>}
    </Card>
  );
}
