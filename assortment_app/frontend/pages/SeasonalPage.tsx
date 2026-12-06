import { Card, EmptyState, LineChart, LoadingState, Table } from "@shared/index";

import { useSeasonal } from "../api";
import { AnalysisGate, QueryProblem } from "../components/AnalysisStates";
import { useBranch, useFeatureGuard } from "../context";
import { monthLabel } from "../format";
import type { Seasonal } from "../types";

const percent = (value: number) => `${Number(value.toFixed(2))}%`;

/** One line per pair: support in % for each month (null when the month has no bills). */
function toSeries(data: Seasonal) {
  return data.series.map((s) => {
    const byMonth = new Map(s.points.map((point) => [point.month, point.support * 100]));
    return {
      key: `${s.product_a.id},${s.product_b.id}`,
      name: `${s.product_a.name} + ${s.product_b.name}`,
      values: data.months.map((month) => byMonth.get(month) ?? null),
    };
  });
}

function SeasonalChart({ branch }: { branch: string }) {
  const seasonal = useSeasonal(branch);
  const forbidden = useFeatureGuard("seasonal", seasonal.error);

  if (seasonal.isPending) return <LoadingState label="Loading months..." />;
  if (seasonal.isError) {
    return (
      <QueryProblem
        error={seasonal.error}
        forbidden={forbidden}
        branch={branch}
        onRetry={() => void seasonal.refetch()}
      />
    );
  }

  const data = seasonal.data;
  if (!data.enough_months) {
    return (
      <EmptyState
        title="Not enough months yet"
        message="We need at least 2 months of sales for this view."
      />
    );
  }
  if (data.series.length === 0) {
    return <EmptyState title="No pairs to show yet" message="Run the analysis again later." />;
  }

  const series = toSeries(data);
  return (
    <Card title="Share of bills with both products, by month">
      <p className="mb-4 text-sm text-slate-600">
        A rising line means the pair is bought together more often in that month.
      </p>
      <LineChart
        title="Share of bills with both products, by month"
        xLabels={data.months}
        series={series}
        formatValue={percent}
        formatX={monthLabel}
      />
      <details className="mt-4 text-sm">
        <summary className="cursor-pointer font-medium text-brand-700">Show as a table</summary>
        <div className="mt-3">
          <Table
            caption="Share of bills with both products, by month"
            headers={["Month", ...series.map((s) => s.name)]}
          >
            {data.months.map((month, index) => (
              <tr key={month}>
                <td className="whitespace-nowrap">{monthLabel(month)}</td>
                {series.map((s) => (
                  <td key={s.key} className="tabular-nums">
                    {s.values[index] === null ? "-" : percent(s.values[index] as number)}
                  </td>
                ))}
              </tr>
            ))}
          </Table>
        </div>
      </details>
    </Card>
  );
}

export default function SeasonalPage() {
  const branch = useBranch();
  return (
    <AnalysisGate branch={branch}>
      <SeasonalChart branch={branch} />
    </AnalysisGate>
  );
}
