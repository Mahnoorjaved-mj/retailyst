import { LoadingState, Table } from "@shared/index";

import { useAlerts } from "../api";
import { ForecastGate, QueryProblem } from "../components/StockStates";
import { useBranch, useFeatureGuard } from "../context";
import { coverText, units } from "../format";

function AlertList({ branch }: { branch: string }) {
  const alerts = useAlerts(branch);
  const forbidden = useFeatureGuard("alerts", alerts.error);

  if (alerts.isPending) return <LoadingState />;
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
    <>
      <p className="text-sm text-slate-600">
        Products that will run out before a new delivery can arrive: the days of stock left are
        fewer than the delivery days. Order these first.
      </p>
      <Table
        caption="Running out soon"
        headers={[
          "Product",
          "Branch",
          "Stock",
          "Sells a day",
          "Days of cover",
          "Delivery",
          "Order",
        ]}
        isEmpty={alerts.data.length === 0}
        emptyMessage="No product is about to run out."
      >
        {alerts.data.map((a) => (
          <tr key={a.id}>
            <td className="text-slate-900">{a.product?.name ?? "-"}</td>
            <td className="whitespace-nowrap">{a.branch?.name ?? "-"}</td>
            <td className="tabular-nums">{units(a.stock)}</td>
            <td className="tabular-nums">{units(a.daily_forecast)}</td>
            <td className="font-medium whitespace-nowrap text-red-700 tabular-nums">
              {coverText(a.days_of_cover)}
            </td>
            <td className="whitespace-nowrap">{a.delivery_days} days</td>
            <td className="font-semibold text-slate-900 tabular-nums">
              {a.reorder_qty.toLocaleString()}
            </td>
          </tr>
        ))}
      </Table>
    </>
  );
}

export default function AlertsPage() {
  const branch = useBranch();
  return (
    <ForecastGate branch={branch}>
      <AlertList branch={branch} />
    </ForecastGate>
  );
}
