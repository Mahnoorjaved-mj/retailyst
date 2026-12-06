import { useState } from "react";

import {
  BarChart,
  Badge,
  Button,
  Card,
  Checkbox,
  Input,
  LoadingState,
  Select,
  Table,
  useDebouncedValue,
} from "@shared/index";

import { useCategoryMargins, useMargins } from "../api";
import { PricingGate, QueryProblem } from "../components/States";
import { useCurrency, useFeatureGuard } from "../context";
import { MARGIN_LABELS, marginRowClass, money, pct } from "../format";
import type { MarginFilters } from "../types";

function CategoryChart() {
  const categories = useCategoryMargins();
  const forbidden = useFeatureGuard("margins", categories.error);
  if (categories.isPending) return <LoadingState label="Loading categories..." />;
  if (categories.isError) {
    return (
      <QueryProblem
        error={categories.error}
        forbidden={forbidden}
        onRetry={() => void categories.refetch()}
      />
    );
  }
  const rows = categories.data.filter((c) => c.margin_pct !== null);
  if (rows.length === 0) {
    return <p className="text-sm text-slate-500">No products with a cost price were sold.</p>;
  }
  const negative = rows.filter((c) => (c.margin_pct ?? 0) < 0);
  return (
    <div className="space-y-2">
      <BarChart
        title="Margin per category"
        valueName="Margin"
        data={rows.map((c) => ({
          key: c.category,
          label: c.category,
          value: Math.max(0, c.margin_pct ?? 0),
        }))}
        formatValue={(v) => pct(v)}
      />
      {negative.length > 0 && (
        <p className="text-sm text-red-700">
          Below cost: {negative.map((c) => `${c.category} (${pct(c.margin_pct)})`).join(", ")}
        </p>
      )}
    </div>
  );
}

function MarginTable({
  filters,
  onPage,
}: {
  filters: MarginFilters;
  onPage: (page: number) => void;
}) {
  const margins = useMargins(filters);
  const forbidden = useFeatureGuard("margins", margins.error);
  const currency = useCurrency();

  if (margins.isPending) return <LoadingState label="Loading margins..." />;
  if (margins.isError) {
    return (
      <QueryProblem
        error={margins.error}
        forbidden={forbidden}
        onRetry={() => void margins.refetch()}
      />
    );
  }
  const { items, total, page, page_size, min_margin_pct, tax_mode } = margins.data;
  const pages = Math.max(1, Math.ceil(total / page_size));

  return (
    <div className={`space-y-3 ${margins.isPlaceholderData ? "opacity-60" : ""}`}>
      <p className="text-sm text-slate-600">
        {total.toLocaleString()} products. Margin = (price without tax - cost) / price without tax
        {tax_mode === "exclusive" ? " (your prices have no tax inside)" : ""}. Your minimum is{" "}
        {pct(min_margin_pct, 2)}.
      </p>
      <Table
        caption="Margin per product"
        headers={[
          "Product",
          "Category",
          "Units",
          "Average price",
          "Cost",
          "Sales without tax",
          "Profit",
          "Margin",
        ]}
        isEmpty={items.length === 0}
        emptyMessage="No products match these filters."
      >
        {items.map((row) => (
          <tr key={row.product_id} className={marginRowClass(row.status)}>
            <td className="font-medium text-slate-900">
              {row.name}
              {row.sku && <span className="block text-xs text-slate-500">{row.sku}</span>}
            </td>
            <td>{row.category ?? "-"}</td>
            <td className="tabular-nums">{row.qty.toLocaleString()}</td>
            <td className="tabular-nums">{money(row.avg_price, currency)}</td>
            <td className="tabular-nums">{money(row.cost_price, currency)}</td>
            <td className="tabular-nums">{money(row.net_revenue, currency)}</td>
            <td className="tabular-nums">{money(row.profit, currency)}</td>
            <td className="whitespace-nowrap">
              <span className="mr-2 tabular-nums">{pct(row.margin_pct)}</span>
              {row.status !== "ok" && (
                <Badge tone={MARGIN_LABELS[row.status].tone}>
                  {MARGIN_LABELS[row.status].label}
                </Badge>
              )}
            </td>
          </tr>
        ))}
      </Table>
      {pages > 1 && (
        <nav aria-label="Pages" className="flex items-center justify-end gap-3 text-sm">
          <Button variant="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>
            Previous
          </Button>
          <span>
            Page {page} of {pages}
          </span>
          <Button variant="secondary" disabled={page >= pages} onClick={() => onPage(page + 1)}>
            Next
          </Button>
        </nav>
      )}
    </div>
  );
}

export default function MarginsPage() {
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const [lowOnly, setLowOnly] = useState(false);
  const [page, setPage] = useState(1);
  const debounced = useDebouncedValue(search, 300);
  const categories = useCategoryMargins();
  const filters: MarginFilters = { category, search: debounced, low_only: lowOnly, page };

  const options = [
    { value: "", label: "All categories" },
    ...(categories.data ?? []).map((c) => ({ value: c.category, label: c.category })),
  ];

  return (
    <PricingGate needsRun={false}>
      <Card title="Margin per category (last 90 days)">
        <CategoryChart />
      </Card>
      <div className="flex flex-wrap items-end gap-4">
        <Select
          label="Category"
          className="w-56"
          options={options}
          value={category}
          onChange={(event) => {
            setCategory(event.target.value);
            setPage(1);
          }}
        />
        <Input
          label="Search"
          className="w-64"
          placeholder="Name or SKU"
          value={search}
          onChange={(event) => {
            setSearch(event.target.value);
            setPage(1);
          }}
        />
        <Checkbox
          label="Only low or below cost"
          checked={lowOnly}
          onChange={(event) => {
            setLowOnly(event.target.checked);
            setPage(1);
          }}
          className="pb-2"
        />
      </div>
      <MarginTable filters={filters} onPage={setPage} />
    </PricingGate>
  );
}
