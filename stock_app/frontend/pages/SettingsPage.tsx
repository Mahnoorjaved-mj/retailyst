import { useState, type FormEvent } from "react";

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
} from "@shared/index";

import { useOrderSettings, useSaveOrderSettings } from "../api";
import { ProductSearch } from "../components/ProductSearch";
import type { OrderSettings, Product, SettingRule } from "../types";

/** A rule being edited: numbers are kept as text until saved. */
interface DraftRule {
  key: string;
  level: "category" | "product";
  category: string | null;
  product: Product | null;
  delivery: string;
  safety: string;
  /** A fixed safety quantity set through the API; kept as it is. */
  safetyQty: number | null;
}

function toDraft(rule: SettingRule, index: number): DraftRule {
  return {
    key: rule.id ?? `rule-${index}`,
    level: rule.level,
    category: rule.category,
    product: rule.product,
    delivery: String(rule.delivery_days),
    safety: rule.safety_days === null ? "" : String(rule.safety_days),
    safetyQty: rule.safety_qty,
  };
}

function validDays(text: string, allowEmpty = false): boolean {
  if (allowEmpty && text.trim() === "") return true;
  const value = Number(text);
  return text.trim() !== "" && Number.isFinite(value) && value >= 0 && value <= 365;
}

function AddRule({
  settings,
  onAdd,
}: {
  settings: OrderSettings;
  onAdd: (rule: DraftRule) => void;
}) {
  const [level, setLevel] = useState<"category" | "product">("category");
  const [category, setCategory] = useState(settings.categories[0] ?? "");
  const [product, setProduct] = useState<Product | null>(null);
  const ready = level === "category" ? Boolean(category) : product !== null;

  return (
    <div className="space-y-3 rounded-md bg-slate-50 p-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <Select
          label="Setting for"
          options={[
            { value: "category", label: "A category" },
            { value: "product", label: "One product" },
          ]}
          value={level}
          onChange={(event) => setLevel(event.target.value as "category" | "product")}
        />
        {level === "category" ? (
          <Select
            label="Category"
            options={settings.categories.map((c) => ({ value: c, label: c }))}
            value={category}
            onChange={(event) => setCategory(event.target.value)}
          />
        ) : (
          <ProductSearch label="Product" selected={product} onSelect={setProduct} />
        )}
      </div>
      <Button
        variant="secondary"
        disabled={!ready}
        onClick={() => {
          onAdd({
            key: `new-${Date.now()}`,
            level,
            category: level === "category" ? category : null,
            product: level === "product" ? product : null,
            delivery: String(settings.delivery_days),
            safety: String(settings.safety_days),
            safetyQty: null,
          });
          setProduct(null);
        }}
      >
        Add setting
      </Button>
    </div>
  );
}

function SettingsForm({ settings }: { settings: OrderSettings }) {
  const save = useSaveOrderSettings();
  const [delivery, setDelivery] = useState(String(settings.delivery_days));
  const [safety, setSafety] = useState(String(settings.safety_days));
  const [rules, setRules] = useState<DraftRule[]>(() => settings.rules.map(toDraft));
  const [problem, setProblem] = useState<string | null>(null);
  const editable = settings.can_edit;

  function update(key: string, change: Partial<DraftRule>) {
    setRules((current) => current.map((r) => (r.key === key ? { ...r, ...change } : r)));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const bad =
      !validDays(delivery) ||
      !validDays(safety) ||
      rules.some((r) => !validDays(r.delivery) || !validDays(r.safety, true));
    if (bad) {
      setProblem("Days must be numbers from 0 to 365.");
      return;
    }
    setProblem(null);
    save.mutate({
      delivery_days: Math.round(Number(delivery)),
      safety_days: Number(safety),
      rules: rules.map((r) => ({
        level: r.level,
        category: r.level === "category" ? r.category : null,
        product_id: r.level === "product" ? (r.product?.id ?? null) : null,
        delivery_days: Math.round(Number(r.delivery)),
        safety_days: r.safety.trim() === "" ? null : Number(r.safety),
        safety_qty: r.safetyQty,
      })),
    });
  }

  return (
    <form onSubmit={submit} className="space-y-6">
      {!editable && (
        <Alert tone="info">Only a Store Admin can change these settings. You can read them.</Alert>
      )}
      <Card title="Whole store">
        <p className="mb-3 text-sm text-slate-600">
          Used for every product unless a category or product has its own setting below.
        </p>
        <div className="grid max-w-xl gap-3 sm:grid-cols-2">
          <Input
            label="Delivery time (days)"
            type="number"
            min="0"
            max="365"
            step="1"
            value={delivery}
            disabled={!editable}
            onChange={(event) => setDelivery(event.target.value)}
            hint="Days from ordering until the goods arrive"
          />
          <Input
            label="Safety stock (days of sales)"
            type="number"
            min="0"
            max="365"
            step="0.5"
            value={safety}
            disabled={!editable}
            onChange={(event) => setSafety(event.target.value)}
            hint="Extra stock in case sales are higher than forecast"
          />
        </div>
      </Card>

      <Card title="Categories and products">
        <p className="mb-3 text-sm text-slate-600">
          The most specific setting wins: product, then category, then the whole store.
        </p>
        <Table
          caption="Category and product settings"
          headers={["For", "Delivery (days)", "Safety (days)", ...(editable ? [""] : [])]}
          isEmpty={rules.length === 0}
          emptyMessage="No special settings. Every product uses the whole-store setting."
        >
          {rules.map((rule) => (
            <tr key={rule.key}>
              <td>
                <span className="text-slate-900">
                  {rule.level === "category" ? rule.category : (rule.product?.name ?? "-")}
                </span>
                <span className="block text-xs text-slate-500">
                  {rule.level === "category" ? "Category" : "Product"}
                </span>
              </td>
              <td>
                <Input
                  label={`Delivery days for ${rule.category ?? rule.product?.name ?? ""}`}
                  className="w-24 [&_label]:sr-only"
                  type="number"
                  min="0"
                  max="365"
                  value={rule.delivery}
                  disabled={!editable}
                  onChange={(event) => update(rule.key, { delivery: event.target.value })}
                />
              </td>
              <td>
                <Input
                  label={`Safety days for ${rule.category ?? rule.product?.name ?? ""}`}
                  className="w-24 [&_label]:sr-only"
                  type="number"
                  min="0"
                  max="365"
                  step="0.5"
                  value={rule.safety}
                  disabled={!editable}
                  onChange={(event) => update(rule.key, { safety: event.target.value })}
                />
              </td>
              {editable && (
                <td>
                  <Button
                    variant="ghost"
                    onClick={() => setRules((current) => current.filter((r) => r.key !== rule.key))}
                  >
                    Remove
                  </Button>
                </td>
              )}
            </tr>
          ))}
        </Table>
        {editable && (
          <div className="mt-4">
            <AddRule
              settings={settings}
              onAdd={(rule) => setRules((current) => [...current, rule])}
            />
          </div>
        )}
      </Card>

      <p className="text-sm text-slate-600">
        Fixed rules: dead stock = no sales for {settings.dead_stock_days} days; forecasts go{" "}
        {settings.horizon_days} days ahead; less than {settings.low_confidence_days / 7} weeks of
        sales gives low confidence.
      </p>

      {editable && (
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" loading={save.isPending}>
            Save settings
          </Button>
          {save.isSuccess && (
            <span className="text-sm text-slate-600">Saved. The next forecast uses them.</span>
          )}
        </div>
      )}
      {problem && <Alert tone="error">{problem}</Alert>}
      {save.isError && <Alert tone="error">{errorText(save.error)}</Alert>}
    </form>
  );
}

export default function SettingsPage() {
  const settings = useOrderSettings();
  if (settings.isPending) return <LoadingState />;
  if (settings.isError) {
    return (
      <ErrorState message={errorText(settings.error)} onRetry={() => void settings.refetch()} />
    );
  }
  return <SettingsForm settings={settings.data} />;
}
