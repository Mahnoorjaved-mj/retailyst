import { useState } from "react";

import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  Select,
  Table,
  errorText,
} from "@shared/index";

import { useVelocity } from "../api";
import { StatCard } from "../components/StatCard";
import { FeatureOff, NoData } from "../components/StockStates";
import { useBranch, useFeatureGuard } from "../context";
import { VELOCITY_LABELS, units } from "../format";
import type { VelocityClass } from "../types";

const FILTERS = [
  { value: "", label: "All items" },
  { value: "fast", label: "Fast only" },
  { value: "middle", label: "Middle only" },
  { value: "slow", label: "Slow only" },
];

export default function VelocityPage() {
  const branch = useBranch();
  const velocity = useVelocity(branch);
  const forbidden = useFeatureGuard("velocity", velocity.error);
  const [only, setOnly] = useState<VelocityClass | "">("");

  if (velocity.isPending) return <LoadingState />;
  if (velocity.isError) {
    if (forbidden) return <FeatureOff />;
    return (
      <ErrorState message={errorText(velocity.error)} onRetry={() => void velocity.refetch()} />
    );
  }

  const data = velocity.data;
  if (data.items.length === 0) return <NoData />;
  const rows = only ? data.items.filter((i) => i.class === only) : data.items;

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Fast items" value={data.counts.fast.toLocaleString()} extra="Top 20%" />
        <StatCard label="Middle" value={data.counts.middle.toLocaleString()} />
        <StatCard label="Slow items" value={data.counts.slow.toLocaleString()} extra="Bottom 30%" />
      </div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <p className="max-w-2xl text-sm text-slate-600">
          Units sold per day in the last {data.days} days. Keep fast items always in stock; check
          whether slow items need less shelf space or a smaller order.
        </p>
        <Select
          label="Show"
          className="w-40"
          options={FILTERS}
          value={only}
          onChange={(event) => setOnly(event.target.value as VelocityClass | "")}
        />
      </div>
      {rows.length === 0 ? (
        <EmptyState title="No items in this group" />
      ) : (
        <Table
          caption="Fast and slow items"
          headers={["Product", "Category", "Units a day", "Sales a day", "Group"]}
        >
          {rows.map((item) => (
            <tr key={item.product?.id}>
              <td className="text-slate-900">{item.product?.name ?? "-"}</td>
              <td>{item.product?.category ?? "-"}</td>
              <td className="tabular-nums">{units(item.units_per_day)}</td>
              <td className="tabular-nums">{Math.round(item.sales_per_day).toLocaleString()}</td>
              <td>
                <Badge tone={VELOCITY_LABELS[item.class].tone}>
                  {VELOCITY_LABELS[item.class].label}
                </Badge>
              </td>
            </tr>
          ))}
        </Table>
      )}
    </div>
  );
}
