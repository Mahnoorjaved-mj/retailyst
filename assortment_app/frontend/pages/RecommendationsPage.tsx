import { useState } from "react";

import { Card, EmptyState, LoadingState } from "@shared/index";

import { useRecommendations } from "../api";
import { AnalysisGate, QueryProblem } from "../components/AnalysisStates";
import { ProductSearch } from "../components/ProductSearch";
import { useBranch, useFeatureGuard } from "../context";
import { pct, productNames } from "../format";
import type { Product } from "../types";

/** How likely the other product is, as a bar from 0 to 100%. */
function ConfidenceBar({ value }: { value: number }) {
  const width = Math.max(0, Math.min(100, value * 100));
  return (
    <div className="flex items-center gap-3">
      <div aria-hidden className="h-2 w-40 overflow-hidden rounded-full bg-brand-100">
        <div className="h-full rounded-full bg-brand-600" style={{ width: `${width}%` }} />
      </div>
      <span className="text-sm font-medium text-slate-700 tabular-nums">{pct(value, 0)}</span>
    </div>
  );
}

function Results({ product, branch }: { product: Product; branch: string }) {
  const result = useRecommendations(product.id, branch);
  const forbidden = useFeatureGuard("recommendations", result.error);

  if (result.isPending) return <LoadingState label="Finding products..." />;
  if (result.isError) {
    return (
      <QueryProblem
        error={result.error}
        forbidden={forbidden}
        branch={branch}
        onRetry={() => void result.refetch()}
      />
    );
  }
  if (result.data.items.length === 0) {
    return (
      <EmptyState
        title="No strong pairs for this product yet"
        message="It is not often bought with one other product. Try another product."
      />
    );
  }
  return (
    <Card title={`Customers who buy ${result.data.product.name} also buy`}>
      <ol className="divide-y divide-slate-100">
        {result.data.items.map((rule) => (
          <li key={rule.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
            <div className="min-w-0">
              <p className="font-medium text-slate-900">{productNames(rule.consequent)}</p>
              <p className="text-sm text-slate-600">{rule.text}</p>
            </div>
            <ConfidenceBar value={rule.confidence} />
          </li>
        ))}
      </ol>
    </Card>
  );
}

export default function RecommendationsPage() {
  const branch = useBranch();
  const [product, setProduct] = useState<Product | null>(null);

  return (
    <AnalysisGate branch={branch}>
      <Card>
        <div className="max-w-md">
          <ProductSearch
            label="Find a product"
            placeholder="Type a product name or SKU"
            selected={product}
            onSelect={setProduct}
          />
        </div>
      </Card>
      {product ? (
        <Results product={product} branch={branch} />
      ) : (
        <EmptyState
          title="Pick a product"
          message="We show up to 5 products that customers often buy with it."
        />
      )}
    </AnalysisGate>
  );
}
