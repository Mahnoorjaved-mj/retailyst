import { useState } from "react";

import { Alert, Button, Checkbox, LoadingState, Table, errorText } from "@shared/index";

import { useCostAlerts, useResolveAlert } from "../api";
import { PricingGate, QueryProblem } from "../components/States";
import { useCurrency, useFeatureGuard } from "../context";
import { dayLabel, money, signedPct } from "../format";

function AlertsTable({ includeResolved }: { includeResolved: boolean }) {
  const alerts = useCostAlerts(includeResolved);
  const forbidden = useFeatureGuard("cost-alerts", alerts.error);
  const resolve = useResolveAlert();
  const currency = useCurrency();

  if (alerts.isPending) return <LoadingState label="Loading cost alerts..." />;
  if (alerts.isError) {
    return (
      <QueryProblem
        error={alerts.error}
        forbidden={forbidden}
        onRetry={() => void alerts.refetch()}
      />
    );
  }

  return (
    <div className="space-y-3">
      {resolve.isError && <Alert tone="error">{errorText(resolve.error)}</Alert>}
      <Table
        caption="Cost change alerts"
        headers={[
          "Product",
          "Cost before",
          "Cost now",
          "Change",
          "Since",
          "Price now",
          "Price to keep your margin",
          "",
        ]}
        isEmpty={alerts.data.length === 0}
        emptyMessage="No cost increases. Alerts show here when a product upload has a higher cost price."
      >
        {alerts.data.map((alert) => (
          <tr key={alert.id} className={alert.resolved_at ? "text-slate-400" : ""}>
            <td className="font-medium text-slate-900">
              {alert.product.name}
              {alert.product.sku && (
                <span className="block text-xs text-slate-500">{alert.product.sku}</span>
              )}
            </td>
            <td className="tabular-nums">{money(alert.old_cost, currency)}</td>
            <td className="tabular-nums">{money(alert.new_cost, currency)}</td>
            <td className="tabular-nums text-red-700">{signedPct(alert.change_pct)}</td>
            <td className="whitespace-nowrap">{dayLabel(alert.changed_on)}</td>
            <td className="tabular-nums">{money(alert.current_price, currency)}</td>
            <td className="tabular-nums font-medium text-slate-900">
              {alert.price_to_keep_margin === null
                ? "-"
                : money(alert.price_to_keep_margin, currency)}
            </td>
            <td>
              {alert.resolved_at ? (
                <span className="text-xs">Done</span>
              ) : (
                <Button
                  variant="secondary"
                  loading={resolve.isPending && resolve.variables === alert.id}
                  onClick={() => resolve.mutate(alert.id)}
                >
                  Mark as done
                </Button>
              )}
            </td>
          </tr>
        ))}
      </Table>
    </div>
  );
}

export default function CostAlertsPage() {
  const [includeResolved, setIncludeResolved] = useState(false);
  return (
    <PricingGate needsRun={false}>
      <p className="text-sm text-slate-600">
        A cost went up since the last product upload. &quot;Price to keep your margin&quot; is the
        shelf price that keeps the same margin % as before: price now × new cost ÷ old cost. Change
        the price in your POS if you agree, then mark the alert as done.
      </p>
      <Checkbox
        label="Show alerts marked as done"
        checked={includeResolved}
        onChange={(event) => setIncludeResolved(event.target.checked)}
      />
      <AlertsTable includeResolved={includeResolved} />
    </PricingGate>
  );
}
