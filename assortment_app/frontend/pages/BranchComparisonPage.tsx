import { useState } from "react";

import { BarChart, Card, EmptyState, LoadingState, Select, Table } from "@shared/index";

import { useBranchComparison } from "../api";
import { AnalysisGate, QueryProblem } from "../components/AnalysisStates";
import { useFeatureGuard } from "../context";
import { pct } from "../format";
import type { BranchRow, Product } from "../types";

const percent = (value: number) => `${Number(value.toFixed(1))}%`;

/** One line on why the branches differ. */
function explain(rows: BranchRow[], a: Product, b: Product): string {
  const withSales = rows.filter((row) => row.bills > 0);
  if (withSales.length < 2)
    return "Only one branch has sales for these products, so there is nothing to compare yet.";
  const sorted = [...withSales].sort((x, y) => y.confidence - x.confidence);
  const high = sorted[0];
  const low = sorted[sorted.length - 1];
  if (high.confidence - low.confidence < 0.05) {
    return `Customers buy ${a.name} and ${b.name} together about the same in every branch.`;
  }
  return `In ${high.name}, ${pct(high.confidence, 0)} of bills with ${a.name} also have ${b.name}; in ${low.name} only ${pct(low.confidence, 0)}. Local taste, the product range or shelf layout can explain the gap.`;
}

function Comparison({ pair, onPair }: { pair: string; onPair: (pair: string) => void }) {
  const result = useBranchComparison(pair);
  const forbidden = useFeatureGuard("branches", result.error);

  if (result.isPending) return <LoadingState label="Loading branches..." />;
  if (result.isError) {
    return (
      <QueryProblem
        error={result.error}
        forbidden={forbidden}
        branch=""
        onRetry={() => void result.refetch()}
      />
    );
  }

  const { product_a: a, product_b: b, branches, pairs } = result.data;
  if (!a || !b) {
    return (
      <EmptyState
        title="No pairs to compare yet"
        message="The last analysis found no products bought together."
      />
    );
  }

  const current = pair || `${a.id},${b.id}`;
  const options = pairs.map((option) => ({
    value: option.key,
    label: `${option.a.name} + ${option.b.name}`,
  }));
  if (!options.some((option) => option.value === current)) {
    options.unshift({ value: current, label: `${a.name} + ${b.name}` });
  }

  return (
    <div className={`space-y-4 transition-opacity ${result.isPlaceholderData ? "opacity-60" : ""}`}>
      <div className="max-w-md">
        <Select
          label="Pair"
          options={options}
          value={current}
          onChange={(event) => onPair(event.target.value)}
        />
      </div>
      <Card title={`Bills with ${a.name} that also have ${b.name}, per branch`}>
        {branches.length === 0 ? (
          <EmptyState title="No branch sales for this pair" />
        ) : (
          <>
            <BarChart
              title={`Confidence per branch for ${a.name} and ${b.name}`}
              valueName="Confidence"
              data={branches.map((row) => ({
                key: row.branch_id,
                label: row.name,
                value: row.confidence * 100,
              }))}
              formatValue={percent}
            />
            <p className="mt-3 text-sm text-slate-600">{explain(branches, a, b)}</p>
          </>
        )}
      </Card>
      <Table
        caption="Branch comparison"
        headers={["Branch", "Bills", "Bills with both", "Support %", "Confidence %", "Lift"]}
        isEmpty={branches.length === 0}
      >
        {branches.map((row) => (
          <tr key={row.branch_id}>
            <td className="font-medium text-slate-900">
              {row.name} <span className="text-xs text-slate-500">({row.code})</span>
            </td>
            <td className="tabular-nums">{row.bills.toLocaleString()}</td>
            <td className="tabular-nums">{row.bills_together.toLocaleString()}</td>
            <td className="tabular-nums">{pct(row.support, 2)}</td>
            <td className="tabular-nums">{pct(row.confidence)}</td>
            <td className="tabular-nums">{row.lift.toFixed(2)}</td>
          </tr>
        ))}
      </Table>
    </div>
  );
}

export default function BranchComparisonPage() {
  const [pair, setPair] = useState("");
  // This view always compares all branches, so it checks the all-branches analysis.
  return (
    <AnalysisGate branch="">
      <p className="text-sm text-slate-600">
        See how often a pair is bought together in each of your branches. This view always uses all
        branches.
      </p>
      <Comparison pair={pair} onPair={setPair} />
    </AnalysisGate>
  );
}
