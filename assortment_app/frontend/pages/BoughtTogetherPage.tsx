import { useState, type FormEvent } from "react";

import {
  Alert,
  ApiError,
  Button,
  Card,
  Input,
  LoadingState,
  Select,
  Switch,
  Table,
  downloadFile,
  errorText,
  useDebouncedValue,
} from "@shared/index";

import { rulesExportPath, useRules, useStartRun } from "../api";
import { AnalysisGate, QueryProblem } from "../components/AnalysisStates";
import { ProductSearch } from "../components/ProductSearch";
import { useBranch, useFeatureGuard } from "../context";
import { MODES, PERIOD_OPTIONS, modeDescription, pct, productNames } from "../format";
import type { ListMode, Period, Product, RuleFilters, RuleSort } from "../types";

/** "run" = no mode filter: every rule the last run kept (useful after an expert run). */
type ModeChoice = ListMode | "run";

const PAGE_SIZE = 50;

const SORT_OPTIONS: { value: RuleSort; label: string }[] = [
  { value: "lift", label: "Strongest link (lift)" },
  { value: "confidence", label: "Most likely (confidence)" },
  { value: "support", label: "Most bills (support)" },
];

function ModeButtons({
  value,
  onChange,
  expert,
}: {
  value: ModeChoice;
  onChange: (mode: ModeChoice) => void;
  expert: boolean;
}) {
  const choices: { key: ModeChoice; label: string }[] = [
    { key: "strong", label: MODES.strong.label },
    { key: "medium", label: MODES.medium.label },
    { key: "all", label: MODES.all.label },
  ];
  if (expert) choices.push({ key: "run", label: "No filter" });
  return (
    <div role="group" aria-label="How strong" className="inline-flex rounded-md shadow-sm">
      {choices.map((choice, index) => {
        const pressed = choice.key === value;
        return (
          <button
            key={choice.key}
            type="button"
            aria-pressed={pressed}
            onClick={() => onChange(choice.key)}
            className={`px-4 py-2 text-sm font-medium ring-1 ring-slate-300 transition ring-inset focus-visible:z-10 focus-visible:outline-2 focus-visible:outline-brand-600 ${
              index === 0 ? "rounded-l-md" : "-ml-px"
            } ${index === choices.length - 1 ? "rounded-r-md" : ""} ${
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

/** Three thresholds in %, and a run with exactly those values. */
function ExpertRunForm({ branch }: { branch: string }) {
  const start = useStartRun();
  const [support, setSupport] = useState("0.5");
  const [confidence, setConfidence] = useState("20");
  const [lift, setLift] = useState("1");
  const [period, setPeriod] = useState<Period>("90d");
  const [problem, setProblem] = useState<string | null>(null);

  function submit(event: FormEvent) {
    event.preventDefault();
    const s = Number(support);
    const c = Number(confidence);
    const l = Number(lift);
    if (!(s > 0 && s <= 100) || !(c > 0 && c <= 100)) {
      setProblem("Support and confidence must be more than 0 and at most 100.");
      return;
    }
    if (!(l >= 0) || lift.trim() === "") {
      setProblem("Lift must be 0 or more.");
      return;
    }
    setProblem(null);
    start.mutate({
      period,
      mode: "expert",
      branch_id: branch || null,
      min_support: s / 100,
      min_confidence: c / 100,
      min_lift: l,
    });
  }

  const conflict = start.error instanceof ApiError && start.error.status === 409;
  return (
    <form onSubmit={submit} className="space-y-3 rounded-md bg-slate-50 p-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Input
          label="Min support %"
          type="number"
          step="0.1"
          min="0"
          max="100"
          value={support}
          onChange={(e) => setSupport(e.target.value)}
          hint="Share of all bills"
        />
        <Input
          label="Min confidence %"
          type="number"
          step="1"
          min="0"
          max="100"
          value={confidence}
          onChange={(e) => setConfidence(e.target.value)}
          hint="Of bills with A, how many have B"
        />
        <Input
          label="Min lift"
          type="number"
          step="0.1"
          min="0"
          value={lift}
          onChange={(e) => setLift(e.target.value)}
          hint="1 = no link, 2 = twice as often"
        />
        <Select
          label="Period"
          options={PERIOD_OPTIONS}
          value={period}
          onChange={(e) => setPeriod(e.target.value as Period)}
        />
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" loading={start.isPending}>
          Run with these values
        </Button>
        {start.isSuccess && (
          <span className="text-sm text-slate-600">
            Started. The list updates when the run is done.
          </span>
        )}
      </div>
      {problem && <Alert tone="error">{problem}</Alert>}
      {start.isError && (
        <Alert tone={conflict ? "warning" : "error"}>{errorText(start.error)}</Alert>
      )}
    </form>
  );
}

function ExportButtons({ branch, filters }: { branch: string; filters: RuleFilters }) {
  const [busy, setBusy] = useState<"csv" | "xlsx" | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function download(kind: "csv" | "xlsx") {
    setBusy(kind);
    setError(null);
    try {
      await downloadFile(rulesExportPath(branch, filters, kind), `bought-together.${kind}`);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button variant="secondary" loading={busy === "csv"} onClick={() => void download("csv")}>
        Export CSV
      </Button>
      <Button variant="secondary" loading={busy === "xlsx"} onClick={() => void download("xlsx")}>
        Export Excel
      </Button>
      {error && <span className="text-sm text-red-700">{error}</span>}
    </div>
  );
}

function RulesTable({
  branch,
  filters,
  expert,
  onPage,
}: {
  branch: string;
  filters: RuleFilters;
  expert: boolean;
  onPage: (page: number) => void;
}) {
  const rules = useRules(branch, filters);
  const forbidden = useFeatureGuard("bought-together", rules.error);

  if (rules.isPending) return <LoadingState label="Loading pairs..." />;
  if (rules.isError) {
    return (
      <QueryProblem
        error={rules.error}
        forbidden={forbidden}
        branch={branch}
        onRetry={() => void rules.refetch()}
      />
    );
  }

  const { items, total, page, page_size } = rules.data;
  const pages = Math.max(1, Math.ceil(total / page_size));
  const headers = ["If a bill has", "It often also has", "What it means", "Bills"];
  if (expert) headers.push("Support %", "Confidence %", "Lift");

  return (
    <div className={`space-y-3 transition-opacity ${rules.isPlaceholderData ? "opacity-60" : ""}`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          {total.toLocaleString()} {total === 1 ? "pair" : "pairs"} found
        </p>
        <ExportButtons branch={branch} filters={filters} />
      </div>
      <Table
        caption="Products bought together"
        headers={headers}
        isEmpty={items.length === 0}
        emptyMessage="No pairs match these filters. Try the All mode or clear a filter."
      >
        {items.map((rule) => (
          <tr key={rule.id}>
            <td className="font-medium text-slate-900">{productNames(rule.antecedent)}</td>
            <td className="font-medium text-slate-900">{productNames(rule.consequent)}</td>
            <td>{rule.text}</td>
            <td className="tabular-nums">{rule.bills_count.toLocaleString()}</td>
            {expert && (
              <>
                <td className="tabular-nums">{pct(rule.support, 2)}</td>
                <td className="tabular-nums">{pct(rule.confidence)}</td>
                <td className="tabular-nums">{rule.lift.toFixed(2)}</td>
              </>
            )}
          </tr>
        ))}
      </Table>
      {pages > 1 && (
        <nav aria-label="Pages" className="flex items-center justify-end gap-3 text-sm">
          <Button variant="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>
            Previous
          </Button>
          <span className="text-slate-600">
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

export default function BoughtTogetherPage() {
  const branch = useBranch();
  const [mode, setMode] = useState<ModeChoice>("medium");
  const [expert, setExpert] = useState(false);
  const [product, setProduct] = useState<Product | null>(null);
  const [category, setCategory] = useState("");
  const [minLift, setMinLift] = useState("");
  const [sort, setSort] = useState<RuleSort>("lift");
  const [page, setPage] = useState(1);
  const debouncedCategory = useDebouncedValue(category.trim(), 400);
  const debouncedLift = useDebouncedValue(minLift.trim(), 400);
  const liftNumber = Number(debouncedLift);

  const filters: RuleFilters = {
    mode: mode === "run" ? undefined : mode,
    product_id: product?.id,
    category: debouncedCategory || undefined,
    min_lift: debouncedLift !== "" && liftNumber >= 0 ? liftNumber : undefined,
    sort,
    page,
    page_size: PAGE_SIZE,
  };

  // Every filter change goes back to page 1.
  function change<T>(set: (value: T) => void) {
    return (value: T) => {
      set(value);
      setPage(1);
    };
  }

  return (
    <AnalysisGate branch={branch}>
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <ModeButtons value={mode} onChange={change(setMode)} expert={expert} />
            <p className="mt-2 text-xs text-slate-500">
              {mode === "run"
                ? "Every pair the last run kept, with the values it was run with."
                : modeDescription(MODES[mode])}
            </p>
          </div>
          <div className="w-full max-w-xs">
            <Switch
              label="Expert"
              description="Show support, confidence and lift, and run with your own values"
              checked={expert}
              onChange={(on) => {
                setExpert(on);
                if (!on && mode === "run") change(setMode)("medium");
              }}
            />
          </div>
        </div>
        {expert && (
          <div className="mt-4">
            <ExpertRunForm branch={branch} />
          </div>
        )}
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <ProductSearch label="Product" selected={product} onSelect={change(setProduct)} />
          <Input
            label="Category"
            value={category}
            placeholder="For example Dairy"
            onChange={(e) => change(setCategory)(e.target.value)}
          />
          <Input
            label="Min lift"
            type="number"
            step="0.1"
            min="0"
            value={minLift}
            placeholder="Any"
            onChange={(e) => change(setMinLift)(e.target.value)}
          />
          <Select
            label="Sort by"
            options={SORT_OPTIONS}
            value={sort}
            onChange={(e) => change(setSort)(e.target.value as RuleSort)}
          />
        </div>
      </Card>
      <RulesTable branch={branch} filters={filters} expert={expert} onPage={setPage} />
    </AnalysisGate>
  );
}
