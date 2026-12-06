import { useState } from "react";

import { Badge, Card, EmptyState, LoadingState, Select, Table } from "@shared/index";

import { useForecast } from "../api";
import { ForecastChart } from "../components/ForecastChart";
import { ProductSearch } from "../components/ProductSearch";
import { StatCard } from "../components/StatCard";
import { ForecastGate, QueryProblem } from "../components/StockStates";
import { useBranch, useFeatureGuard } from "../context";
import { MODEL_LABELS, accuracy, pct, units } from "../format";
import type { Product } from "../types";

const DAY_OPTIONS = [
  { value: "7", label: "Next 7 days" },
  { value: "14", label: "Next 14 days" },
  { value: "30", label: "Next 30 days" },
];

function ProductForecastView({ product, branch }: { product: Product; branch: string }) {
  const [days, setDays] = useState(14);
  const forecast = useForecast(product.id, branch, days);
  const forbidden = useFeatureGuard("forecast", forecast.error);

  if (forecast.isPending) return <LoadingState />;
  if (forecast.isError) {
    return (
      <QueryProblem
        error={forecast.error}
        forbidden={forbidden}
        onRetry={() => void forecast.refetch()}
      />
    );
  }

  const data = forecast.data;
  if (data.forecast.length === 0) {
    return (
      <EmptyState
        title="No forecast for this product"
        message="It has no sales in the last year in the chosen branches."
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label={`Expected sales, next ${days} days`}
          value={units(data.total)}
          extra={data.confidence === "low" && <Badge tone="amber">Low confidence</Badge>}
        />
        <StatCard
          label="Model used"
          value={data.model ? MODEL_LABELS[data.model] : "-"}
          extra="Picked per product and branch: the one with the smallest error"
        />
        <StatCard
          label="Accuracy on the last 4 weeks"
          value={accuracy(data.wape)}
          extra={data.wape === null ? "Not measured yet" : `Average error ${pct(data.wape)} (WAPE)`}
        />
      </div>
      {data.confidence === "low" && (
        <p className="text-sm text-amber-800">
          Low confidence: this product has less than 8 weeks of sales in a branch, so the forecast
          can be far off.
        </p>
      )}
      <Card
        title={`${data.product.name}: last 8 weeks and forecast`}
        actions={
          <Select
            label="Days ahead"
            hideLabel
            className="w-40"
            options={DAY_OPTIONS}
            value={String(days)}
            onChange={(event) => setDays(Number(event.target.value))}
          />
        }
      >
        <ForecastChart
          title={`Daily sales and forecast of ${data.product.name}`}
          history={data.history}
          forecast={data.forecast}
        />
      </Card>
      {data.branches.length > 1 && (
        <Table
          caption="Model per branch"
          headers={["Branch", "Model", "Error (WAPE)", "Confidence"]}
        >
          {data.branches.map((b) => (
            <tr key={b.branch_id}>
              <td>{b.branch?.name ?? "-"}</td>
              <td>{MODEL_LABELS[b.model]}</td>
              <td className="tabular-nums">{b.wape === null ? "-" : pct(b.wape)}</td>
              <td>
                {b.confidence === "low" ? (
                  <Badge tone="amber">Low confidence</Badge>
                ) : (
                  <Badge tone="green">Normal</Badge>
                )}
              </td>
            </tr>
          ))}
        </Table>
      )}
    </div>
  );
}

export default function ForecastPage() {
  const branch = useBranch();
  const [product, setProduct] = useState<Product | null>(null);
  return (
    <ForecastGate branch={branch}>
      <div className="max-w-md">
        <ProductSearch label="Product" selected={product} onSelect={setProduct} />
      </div>
      {product ? (
        <ProductForecastView product={product} branch={branch} />
      ) : (
        <EmptyState
          title="Pick a product"
          message="See its sales in the last 8 weeks and the forecast for the next days."
        />
      )}
    </ForecastGate>
  );
}
