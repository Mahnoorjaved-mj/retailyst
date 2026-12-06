import { useState, type FormEvent } from "react";
import { Link } from "react-router";

import {
  Alert,
  Button,
  Card,
  ErrorState,
  Input,
  LoadingState,
  Select,
  Table,
  errorText,
  formatDateTime,
} from "@shared/index";

import { useRules, useSaveRules } from "../api";
import { ProductPicker } from "../components/ProductPicker";
import { FeatureOff } from "../components/States";
import { useFeatureGuard } from "../context";
import { ROUNDING_LABELS, money, pct, taxText } from "../format";
import type { MaxPrice, PriceRules, Rounding } from "../types";

const ORDER = [
  "Max change: the new price stays within this % of the current price.",
  "Minimum margin: the new price keeps at least this margin (on the price without tax).",
  "Max price: the new price is not above the product's max price, if you set one.",
  "Rounding: the price is rounded, but never so that it breaks one of the rules above.",
];

function TaxCard({ rules }: { rules: PriceRules }) {
  return (
    <Card title="Tax">
      <p className="text-sm text-slate-700">{taxText(rules.tax_mode, rules.gst_rate_pct)}</p>
      <p className="mt-2 text-sm text-slate-500">
        This is your store setting &quot;Prices include tax&quot;. A Store Admin can change it in{" "}
        <Link to="/settings/store" className="font-medium text-brand-700 hover:underline">
          Settings, Store settings
        </Link>
        . The {rules.gst_rate_pct}% rate is the same for all products for now.
      </p>
    </Card>
  );
}

function ReadOnlyRules({ rules }: { rules: PriceRules }) {
  return (
    <Card title="Your price rules">
      <dl className="grid gap-3 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-slate-500">Minimum margin</dt>
          <dd className="text-slate-900">{pct(rules.min_margin_pct, 2)}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Max change</dt>
          <dd className="text-slate-900">{pct(rules.max_change_pct, 2)}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Rounding</dt>
          <dd className="text-slate-900">{ROUNDING_LABELS[rules.rounding]}</dd>
        </div>
      </dl>
      <p className="mt-3 text-sm text-slate-500">
        {rules.max_prices.length} products have a max price. Only a Store Admin can change the
        rules.
      </p>
    </Card>
  );
}

function RulesForm({ rules }: { rules: PriceRules }) {
  const save = useSaveRules();
  const [minMargin, setMinMargin] = useState(String(rules.min_margin_pct));
  const [maxChange, setMaxChange] = useState(String(rules.max_change_pct));
  const [rounding, setRounding] = useState<Rounding>(rules.rounding);
  const [maxPrices, setMaxPrices] = useState<MaxPrice[]>(rules.max_prices);
  const [problem, setProblem] = useState<string | null>(null);

  function submit(event: FormEvent) {
    event.preventDefault();
    const m = Number(minMargin);
    const c = Number(maxChange);
    if (minMargin.trim() === "" || !(m >= 0 && m < 100)) {
      setProblem("Minimum margin must be from 0 to 99.99%.");
      return;
    }
    if (!(c > 0 && c <= 100)) {
      setProblem("Max change must be more than 0 and at most 100%.");
      return;
    }
    if (maxPrices.some((p) => !(p.max_price > 0))) {
      setProblem("Every max price must be more than 0.");
      return;
    }
    setProblem(null);
    save.mutate({
      min_margin_pct: m,
      max_change_pct: c,
      rounding,
      max_prices: maxPrices.map((p) => ({ product_id: p.product_id, max_price: p.max_price })),
    });
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Card title="Your price rules">
        <div className="grid gap-4 sm:grid-cols-3">
          <Input
            label="Minimum margin %"
            type="number"
            step="0.5"
            min="0"
            max="99.99"
            value={minMargin}
            onChange={(e) => setMinMargin(e.target.value)}
            hint="On the price without tax"
          />
          <Input
            label="Max change %"
            type="number"
            step="0.5"
            min="0.5"
            max="100"
            value={maxChange}
            onChange={(e) => setMaxChange(e.target.value)}
            hint="Up or down, from the current price"
          />
          <Select
            label="Rounding"
            value={rounding}
            onChange={(e) => setRounding(e.target.value as Rounding)}
            options={rules.rounding_options.map((r) => ({ value: r, label: ROUNDING_LABELS[r] }))}
          />
        </div>
        <ol className="mt-4 list-decimal space-y-1 pl-5 text-sm text-slate-600">
          {ORDER.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ol>
        <p className="mt-2 text-sm text-slate-500">
          If no price meets every rule, there is no suggestion for that product.
        </p>
      </Card>

      <Card title="Max price per product (optional)">
        <div className="mb-4 max-w-md">
          <ProductPicker
            label="Add a product"
            onSelect={(product) =>
              setMaxPrices((current) =>
                current.some((p) => p.product_id === product.id)
                  ? current
                  : [
                      ...current,
                      {
                        product_id: product.id,
                        name: product.name,
                        sku: product.sku,
                        max_price: 0,
                      },
                    ],
              )
            }
          />
        </div>
        <Table
          caption="Max prices"
          headers={["Product", "Max price", ""]}
          isEmpty={maxPrices.length === 0}
          emptyMessage="No max prices. Suggestions can go up to your max change."
        >
          {maxPrices.map((row) => (
            <tr key={row.product_id}>
              <td className="font-medium text-slate-900">
                {row.name}
                {row.sku && <span className="block text-xs text-slate-500">{row.sku}</span>}
              </td>
              <td>
                <Input
                  label={`Max price for ${row.name}`}
                  className="w-40 [&>label]:sr-only"
                  type="number"
                  step="0.01"
                  min="0.01"
                  value={row.max_price || ""}
                  onChange={(e) =>
                    setMaxPrices((current) =>
                      current.map((p) =>
                        p.product_id === row.product_id
                          ? { ...p, max_price: Number(e.target.value) }
                          : p,
                      ),
                    )
                  }
                />
              </td>
              <td>
                <Button
                  variant="ghost"
                  onClick={() =>
                    setMaxPrices((current) =>
                      current.filter((p) => p.product_id !== row.product_id),
                    )
                  }
                >
                  Remove
                </Button>
              </td>
            </tr>
          ))}
        </Table>
      </Card>

      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" loading={save.isPending}>
          Save rules
        </Button>
        {save.isSuccess && (
          <span className="text-sm text-slate-600">
            Saved. Run pricing again to get suggestions with the new rules.
          </span>
        )}
        {rules.updated_at && (
          <span className="text-xs text-slate-500">
            Last change {formatDateTime(rules.updated_at)}
          </span>
        )}
      </div>
      {problem && <Alert tone="error">{problem}</Alert>}
      {save.isError && <Alert tone="error">{errorText(save.error)}</Alert>}
    </form>
  );
}

export default function RulesPage() {
  const rules = useRules();
  const forbidden = useFeatureGuard("rules", rules.error);
  if (forbidden) return <FeatureOff />;
  if (rules.isPending) return <LoadingState />;
  if (rules.isError) {
    return <ErrorState message={errorText(rules.error)} onRetry={() => void rules.refetch()} />;
  }
  const data = rules.data;
  return (
    <div className="space-y-4">
      {data.can_edit ? <RulesForm rules={data} /> : <ReadOnlyRules rules={data} />}
      {!data.can_edit && data.max_prices.length > 0 && (
        <Table caption="Max prices" headers={["Product", "Max price"]}>
          {data.max_prices.map((row) => (
            <tr key={row.product_id}>
              <td>{row.name}</td>
              <td className="tabular-nums">{money(row.max_price, data.currency)}</td>
            </tr>
          ))}
        </Table>
      )}
      <TaxCard rules={data} />
    </div>
  );
}
