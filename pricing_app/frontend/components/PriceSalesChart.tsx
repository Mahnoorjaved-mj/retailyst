import { EmptyState, ErrorState, LineChart, LoadingState, errorText } from "@shared/index";

import { useProductElasticity } from "../api";
import { useCurrency, useFeatureGuard } from "../context";
import { dayLabel, money } from "../format";
import { FeatureOff } from "./States";
import { ElasticityBadge } from "./ElasticityBadge";

function meaning(value: number): string {
  if (value >= 0) return "Sales did not drop when the price went up, so there is no suggestion.";
  if (value < -1) {
    return `Sales react strongly to price: 1% higher price, about ${Math.abs(value).toFixed(1)}% fewer units.`;
  }
  return `Sales hardly react to price: 1% higher price, about ${Math.abs(value).toFixed(1)}% fewer units.`;
}

/** Weekly price and units sold for one product, with its elasticity. */
export function PriceSalesChart({ productId }: { productId: string }) {
  const query = useProductElasticity(productId);
  const forbidden = useFeatureGuard("sensitivity", query.error);
  const currency = useCurrency();

  if (forbidden) return <FeatureOff />;
  if (query.isPending) return <LoadingState label="Loading weekly sales..." />;
  if (query.isError) {
    return <ErrorState message={errorText(query.error)} onRetry={() => void query.refetch()} />;
  }

  const { product, points, elasticity, min_weeks, min_price_levels } = query.data;
  if (points.length === 0) {
    return <EmptyState title="No sales" message="This product has no sales in the last year." />;
  }
  const weeks = points.map((p) => p.week_start);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="text-base font-semibold text-slate-900">{product.name}</h3>
        {elasticity ? (
          <>
            <span className="text-sm text-slate-700">
              Elasticity <strong className="tabular-nums">{elasticity.value.toFixed(2)}</strong>
              {elasticity.r2 !== null && (
                <span className="text-slate-500"> · R² {elasticity.r2.toFixed(2)}</span>
              )}
              <span className="text-slate-500"> · {elasticity.points} weeks</span>
            </span>
            <ElasticityBadge source={elasticity.source} />
          </>
        ) : (
          <span className="text-sm text-slate-500">No elasticity in the last run</span>
        )}
      </div>
      <p className="text-sm text-slate-600">
        {elasticity
          ? meaning(elasticity.value)
          : `A product needs ${min_weeks} weeks with sales and ${min_price_levels} different prices, or another product in its category with its own estimate.`}
        {elasticity?.source === "category" &&
          " This product's price has not changed enough, so we use its category average."}
      </p>
      <div className="grid gap-6 lg:grid-cols-2">
        <div>
          <p className="mb-2 text-sm font-medium text-slate-700">Average price per week</p>
          <LineChart
            title={`Average price per week of ${product.name}`}
            xLabels={weeks}
            series={[{ key: "price", name: "Price", values: points.map((p) => p.price) }]}
            formatValue={(v) => money(v, currency)}
            formatX={dayLabel}
          />
        </div>
        <div>
          <p className="mb-2 text-sm font-medium text-slate-700">Units sold per week</p>
          <LineChart
            title={`Units sold per week of ${product.name}`}
            xLabels={weeks}
            series={[{ key: "qty", name: "Units", values: points.map((p) => p.qty) }]}
            formatValue={(v) => v.toLocaleString(undefined, { maximumFractionDigits: 1 })}
            formatX={dayLabel}
          />
        </div>
      </div>
    </div>
  );
}
