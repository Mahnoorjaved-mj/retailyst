import { useState } from "react";

import { Button, Card, LoadingState, Table } from "@shared/index";

import { useElasticityList } from "../api";
import { ElasticityBadge } from "../components/ElasticityBadge";
import { PriceSalesChart } from "../components/PriceSalesChart";
import { ProductPicker } from "../components/ProductPicker";
import { PricingGate, QueryProblem } from "../components/States";
import { useFeatureGuard } from "../context";
import type { ProductRef } from "../types";

function ElasticityTable({ onPick }: { onPick: (product: ProductRef) => void }) {
  const list = useElasticityList();
  const forbidden = useFeatureGuard("sensitivity", list.error);
  if (list.isPending) return <LoadingState label="Loading price sensitivity..." />;
  if (list.isError) {
    return (
      <QueryProblem error={list.error} forbidden={forbidden} onRetry={() => void list.refetch()} />
    );
  }
  const own = list.data.items.filter((i) => i.source === "own").length;
  return (
    <div className="space-y-2">
      <p className="text-sm text-slate-600">
        {own} products measured from their own price changes; {list.data.items.length - own} use
        their category average.
      </p>
      <Table
        caption="Price sensitivity per product"
        headers={["Product", "Category", "Elasticity", "R²", "Weeks", "Based on", ""]}
        isEmpty={list.data.items.length === 0}
      >
        {list.data.items.map((row) => (
          <tr key={row.product.id}>
            <td className="font-medium text-slate-900">{row.product.name}</td>
            <td>{row.product.category ?? "-"}</td>
            <td className="tabular-nums">{row.value.toFixed(2)}</td>
            <td className="tabular-nums">{row.r2 === null ? "-" : row.r2.toFixed(2)}</td>
            <td className="tabular-nums">{row.points}</td>
            <td>
              <ElasticityBadge source={row.source} />
            </td>
            <td>
              <Button variant="ghost" onClick={() => onPick(row.product)}>
                Show chart
              </Button>
            </td>
          </tr>
        ))}
      </Table>
    </div>
  );
}

export default function SensitivityPage() {
  const [product, setProduct] = useState<ProductRef | null>(null);
  return (
    <PricingGate needsRun>
      <p className="text-sm text-slate-600">
        Elasticity tells how units sold change when the price changes. -2 means: 1% higher price,
        about 2% fewer units. Below -1 sales react strongly; between -1 and 0 they hardly react.
      </p>
      <Card title="Price vs sales for one product">
        <div className="mb-4 max-w-md">
          <ProductPicker label="Product" onSelect={setProduct} />
        </div>
        {product ? (
          <PriceSalesChart productId={product.id} />
        ) : (
          <p className="text-sm text-slate-500">Pick a product, or click Show chart below.</p>
        )}
      </Card>
      <ElasticityTable
        onPick={(p) => {
          setProduct(p);
          window.scrollTo?.({ top: 0, behavior: "smooth" });
        }}
      />
    </PricingGate>
  );
}
