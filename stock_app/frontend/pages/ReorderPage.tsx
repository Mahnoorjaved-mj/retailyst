import { useState } from "react";

import {
  Button,
  Checkbox,
  Input,
  LoadingState,
  Select,
  Table,
  useDebouncedValue,
} from "@shared/index";

import { useReorderList } from "../api";
import { ExportButtons } from "../components/ExportButtons";
import { ForecastGate, QueryProblem } from "../components/StockStates";
import { useBranch, useFeatureGuard } from "../context";
import { coverText, units } from "../format";
import type { ReorderFilters } from "../types";

const PAGE_SIZE = 50;

function ReorderTable({ branch }: { branch: string }) {
  const [category, setCategory] = useState("");
  const [text, setText] = useState("");
  const [showAll, setShowAll] = useState(false);
  const [page, setPage] = useState(1);
  const search = useDebouncedValue(text, 300).trim();
  const filters: ReorderFilters = {
    category: category || undefined,
    search: search || undefined,
    show_all: showAll || undefined,
    page,
    page_size: PAGE_SIZE,
  };
  const list = useReorderList(branch, filters);
  const forbidden = useFeatureGuard("reorder", list.error);

  if (list.isPending) return <LoadingState />;
  if (list.isError) {
    return (
      <QueryProblem error={list.error} forbidden={forbidden} onRetry={() => void list.refetch()} />
    );
  }

  const data = list.data;
  const pages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
  const categoryOptions = [
    { value: "", label: "All categories" },
    ...data.categories.map((c) => ({ value: c, label: c })),
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-wrap items-end gap-3">
          <Input
            label="Search"
            type="search"
            className="w-56"
            placeholder="Product name or SKU"
            value={text}
            onChange={(event) => {
              setText(event.target.value);
              setPage(1);
            }}
          />
          <Select
            label="Category"
            className="w-48"
            options={categoryOptions}
            value={category}
            onChange={(event) => {
              setCategory(event.target.value);
              setPage(1);
            }}
          />
          <Checkbox
            label="Also show items with enough stock"
            checked={showAll}
            onChange={(event) => {
              setShowAll(event.target.checked);
              setPage(1);
            }}
          />
        </div>
        <ExportButtons branch={branch} filters={filters} />
      </div>

      <p className="text-sm text-slate-600">
        Reorder quantity = forecast during the delivery time + safety stock - stock on hand. Most
        urgent first.
      </p>

      <Table
        caption="Reorder list"
        headers={["Product", "Branch", "Stock", "Days of cover", "Reorder qty", "Why"]}
        isEmpty={data.items.length === 0}
        emptyMessage={
          showAll || category || search
            ? "No items match these filters."
            : "Nothing to reorder right now. Every item has enough stock."
        }
      >
        {data.items.map((item) => (
          <tr key={`${item.product?.id}-${item.branch?.id}`}>
            <td>
              <span className="text-slate-900">{item.product?.name ?? "-"}</span>
              <span className="block text-xs text-slate-500">
                {[item.product?.sku, item.product?.category].filter(Boolean).join(" · ")}
              </span>
            </td>
            <td className="whitespace-nowrap">{item.branch?.name ?? "-"}</td>
            <td className="tabular-nums">{units(item.stock_on_hand)}</td>
            <td className="whitespace-nowrap tabular-nums">{coverText(item.days_of_cover)}</td>
            <td className="font-semibold text-slate-900 tabular-nums">
              {item.reorder_qty.toLocaleString()}
            </td>
            <td>
              {item.reason}
              <span className="block text-xs text-slate-500">
                Forecast {units(item.forecast_during_delivery)} in {item.delivery_days} days +
                safety {units(item.safety_stock)}
              </span>
            </td>
          </tr>
        ))}
      </Table>

      {pages > 1 && (
        <div className="flex items-center justify-between text-sm text-slate-600">
          <span>
            Page {page} of {pages} ({data.total.toLocaleString()} items)
          </span>
          <div className="flex gap-2">
            <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
              Previous
            </Button>
            <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

export default function ReorderPage() {
  const branch = useBranch();
  return (
    <ForecastGate branch={branch}>
      <ReorderTable branch={branch} />
    </ForecastGate>
  );
}
