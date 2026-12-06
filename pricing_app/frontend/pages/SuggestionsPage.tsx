import { useState, type ReactNode } from "react";

import {
  Alert,
  Button,
  Checkbox,
  LoadingState,
  Modal,
  Table,
  downloadFile,
  errorText,
} from "@shared/index";

import { exportPath, useAfterExport, useBulkDecide, useDecide, useSuggestions } from "../api";
import { ElasticityBadge } from "../components/ElasticityBadge";
import { PosBanner } from "../components/PosBanner";
import { PriceSalesChart } from "../components/PriceSalesChart";
import { PricingGate, QueryProblem } from "../components/States";
import { useCurrency, useFeatureGuard } from "../context";
import { money, signedMoney, signedPct } from "../format";
import type { Suggestion, SuggestionStatus } from "../types";

const STATUS_CHOICES: { key: SuggestionStatus; label: string }[] = [
  { key: "new", label: "Waiting" },
  { key: "accepted", label: "Accepted" },
  { key: "rejected", label: "Rejected" },
  { key: "exported", label: "Exported" },
];

function StatusButtons({
  value,
  onChange,
}: {
  value: SuggestionStatus;
  onChange: (status: SuggestionStatus) => void;
}) {
  return (
    <div role="group" aria-label="Show" className="inline-flex rounded-md shadow-sm">
      {STATUS_CHOICES.map((choice, index) => {
        const pressed = choice.key === value;
        return (
          <button
            key={choice.key}
            type="button"
            aria-pressed={pressed}
            onClick={() => onChange(choice.key)}
            className={`px-4 py-2 text-sm font-medium ring-1 ring-slate-300 transition ring-inset focus-visible:z-10 focus-visible:outline-2 focus-visible:outline-brand-600 ${
              index === 0 ? "rounded-l-md" : "-ml-px"
            } ${index === STATUS_CHOICES.length - 1 ? "rounded-r-md" : ""} ${
              pressed
                ? "bg-brand-600 text-white ring-brand-600"
                : "bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            {choice.label}
          </button>
        );
      })}
    </div>
  );
}

function ExportBox() {
  const [busy, setBusy] = useState<"csv" | "xlsx" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [again, setAgain] = useState(false);
  const afterExport = useAfterExport();

  async function download(kind: "csv" | "xlsx") {
    setBusy(kind);
    setError(null);
    try {
      const day = new Date().toISOString().slice(0, 10);
      await downloadFile(exportPath(kind, again), `new-prices-${day}.${kind}`);
      await afterExport();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-3 rounded-md bg-slate-50 p-3">
      <span className="text-sm text-slate-700">Accepted prices for your POS:</span>
      <Button variant="secondary" loading={busy === "csv"} onClick={() => void download("csv")}>
        Export CSV
      </Button>
      <Button variant="secondary" loading={busy === "xlsx"} onClick={() => void download("xlsx")}>
        Export Excel
      </Button>
      <Checkbox
        label="Include prices exported before"
        checked={again}
        onChange={(event) => setAgain(event.target.checked)}
      />
      {error && <span className="text-sm text-red-700">{error}</span>}
    </div>
  );
}

function SuggestionRow({
  s,
  selected,
  onToggle,
  canApprove,
  onChart,
}: {
  s: Suggestion;
  selected: boolean;
  onToggle: () => void;
  canApprove: boolean;
  onChart: () => void;
}) {
  const decide = useDecide();
  const currency = useCurrency();
  const open = s.status === "new" || s.status === "accepted" || s.status === "rejected";
  return (
    <tr>
      {canApprove && (
        <td>
          {open && (
            <input
              type="checkbox"
              aria-label={`Select ${s.product.name}`}
              className="h-4 w-4 accent-brand-600"
              checked={selected}
              onChange={onToggle}
            />
          )}
        </td>
      )}
      <td className="font-medium text-slate-900">
        <button type="button" className="text-left hover:underline" onClick={onChart}>
          {s.product.name}
        </button>
        {s.product.sku && <span className="block text-xs text-slate-500">{s.product.sku}</span>}
      </td>
      <td className="tabular-nums">{money(s.current_price, currency)}</td>
      <td className="tabular-nums whitespace-nowrap">
        <span className="font-semibold text-slate-900">{money(s.suggested_price, currency)}</span>
        <span className="block text-xs text-slate-500">{signedPct(s.change_pct)}</span>
      </td>
      <td className="min-w-72 text-sm">{s.reason}</td>
      <td className="whitespace-nowrap text-sm">
        <span className="block">{signedPct(s.expected_qty_change_pct)} units</span>
        <span className="block text-slate-500">
          {signedMoney(s.expected_profit_change, currency)} profit / week
        </span>
      </td>
      <td className="whitespace-nowrap">
        <span className="mr-1 tabular-nums">{s.elasticity.toFixed(2)}</span>
        <ElasticityBadge source={s.elasticity_source} />
      </td>
      {canApprove && (
        <td className="whitespace-nowrap">
          {s.status === "exported" ? (
            <span className="text-xs text-slate-500">Exported</span>
          ) : (
            <div className="flex gap-2">
              {s.status !== "accepted" && (
                <Button
                  variant="secondary"
                  loading={decide.isPending && decide.variables?.action === "accept"}
                  onClick={() => decide.mutate({ id: s.id, action: "accept" })}
                  aria-label={`Accept ${s.product.name}`}
                >
                  Accept
                </Button>
              )}
              {s.status !== "rejected" && (
                <Button
                  variant="ghost"
                  loading={decide.isPending && decide.variables?.action === "reject"}
                  onClick={() => decide.mutate({ id: s.id, action: "reject" })}
                  aria-label={`Reject ${s.product.name}`}
                >
                  Reject
                </Button>
              )}
            </div>
          )}
          {decide.isError && <p className="mt-1 text-xs text-red-700">{errorText(decide.error)}</p>}
        </td>
      )}
    </tr>
  );
}

function SuggestionList({ status }: { status: SuggestionStatus }) {
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<ReadonlySet<string>>(() => new Set());
  const [chartFor, setChartFor] = useState<Suggestion | null>(null);
  const suggestions = useSuggestions(status, page);
  const forbidden = useFeatureGuard("suggestions", suggestions.error);
  const bulk = useBulkDecide();

  if (suggestions.isPending) return <LoadingState label="Loading suggestions..." />;
  if (suggestions.isError) {
    return (
      <QueryProblem
        error={suggestions.error}
        forbidden={forbidden}
        onRetry={() => void suggestions.refetch()}
      />
    );
  }

  const { items, total, page_size, can_approve } = suggestions.data;
  const pages = Math.max(1, Math.ceil(total / page_size));
  const selectable = items.filter((s) => s.status !== "exported");
  const allSelected = selectable.length > 0 && selectable.every((s) => selected.has(s.id));

  function toggle(id: string) {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function runBulk(action: "accept" | "reject") {
    bulk.mutate({ ids: [...selected], action }, { onSuccess: () => setSelected(new Set()) });
  }

  const headers: ReactNode[] = [
    "Product",
    "Price now",
    "Suggested",
    "Why",
    "Expected effect",
    "Elasticity",
  ];
  if (can_approve) {
    headers.unshift(
      <input
        key="all"
        type="checkbox"
        aria-label="Select all"
        className="h-4 w-4 accent-brand-600"
        checked={allSelected}
        onChange={() => setSelected(allSelected ? new Set() : new Set(selectable.map((s) => s.id)))}
      />,
    );
    headers.push("Decision");
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          {total.toLocaleString()} {total === 1 ? "suggestion" : "suggestions"}
          {!can_approve && " · You can view suggestions; ask your Store Admin to approve prices."}
        </p>
        {can_approve && selected.size > 0 && (
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-700">{selected.size} selected</span>
            <Button loading={bulk.isPending} onClick={() => runBulk("accept")}>
              Accept selected
            </Button>
            <Button variant="secondary" loading={bulk.isPending} onClick={() => runBulk("reject")}>
              Reject selected
            </Button>
          </div>
        )}
      </div>
      {bulk.isError && <Alert tone="error">{errorText(bulk.error)}</Alert>}
      <Table
        caption="Price suggestions"
        headers={headers}
        isEmpty={items.length === 0}
        emptyMessage={
          status === "new"
            ? "No suggestions waiting. Run pricing again after new sales or rule changes."
            : "Nothing here yet."
        }
      >
        {items.map((s) => (
          <SuggestionRow
            key={s.id}
            s={s}
            selected={selected.has(s.id)}
            onToggle={() => toggle(s.id)}
            canApprove={can_approve}
            onChart={() => setChartFor(s)}
          />
        ))}
      </Table>
      {pages > 1 && (
        <nav aria-label="Pages" className="flex items-center justify-end gap-3 text-sm">
          <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span>
            Page {page} of {pages}
          </span>
          <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </nav>
      )}
      <Modal
        open={chartFor !== null}
        onClose={() => setChartFor(null)}
        title="Price and sales per week"
        size="lg"
      >
        {chartFor && <PriceSalesChart productId={chartFor.product.id} />}
      </Modal>
      {can_approve && <ExportBox />}
    </div>
  );
}

export default function SuggestionsPage() {
  const [status, setStatus] = useState<SuggestionStatus>("new");
  return (
    <PricingGate needsRun>
      <PosBanner />
      <StatusButtons value={status} onChange={setStatus} />
      <SuggestionList key={status} status={status} />
    </PricingGate>
  );
}
