import { LoadingState, Table } from "@shared/index";

import { useDeadStock } from "../api";
import { StatCard } from "../components/StatCard";
import { ForecastGate, QueryProblem } from "../components/StockStates";
import { useBranch, useFeatureGuard } from "../context";
import { dayLabel, money, units } from "../format";

function DeadStockList({ branch }: { branch: string }) {
  const dead = useDeadStock(branch);
  const forbidden = useFeatureGuard("dead-stock", dead.error);

  if (dead.isPending) return <LoadingState />;
  if (dead.isError) {
    return (
      <QueryProblem error={dead.error} forbidden={forbidden} onRetry={() => void dead.refetch()} />
    );
  }

  const data = dead.data;
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <StatCard
          label="Money stuck in dead stock"
          value={money(data.total_value, data.currency)}
        />
        <StatCard label="Items" value={data.items.length.toLocaleString()} />
      </div>
      <p className="text-sm text-slate-600">
        Products with stock on the shelf and no sales for {data.days} days or more. Money stuck =
        stock x cost price (shown when the cost price is known). Think about a discount, a bundle or
        moving them to another branch.
      </p>
      <Table
        caption="Dead stock"
        headers={["Product", "Branch", "Stock", "Last sale", "Days without sales", "Money stuck"]}
        isEmpty={data.items.length === 0}
        emptyMessage="No dead stock. Every product with stock sold in the last 60 days."
      >
        {data.items.map((item) => (
          <tr key={item.id}>
            <td>
              <span className="text-slate-900">{item.product?.name ?? "-"}</span>
              <span className="block text-xs text-slate-500">{item.product?.category ?? ""}</span>
            </td>
            <td className="whitespace-nowrap">{item.branch?.name ?? "-"}</td>
            <td className="tabular-nums">{units(item.stock)}</td>
            <td className="whitespace-nowrap">
              {item.last_sale ? dayLabel(item.last_sale) : "No sale on record"}
            </td>
            <td className="tabular-nums">
              {item.days_without_sales === null ? "-" : item.days_without_sales.toLocaleString()}
            </td>
            <td className="font-medium text-slate-900 tabular-nums">
              {money(item.money_stuck, data.currency)}
            </td>
          </tr>
        ))}
      </Table>
    </>
  );
}

export default function DeadStockPage() {
  const branch = useBranch();
  return (
    <ForecastGate branch={branch}>
      <DeadStockList branch={branch} />
    </ForecastGate>
  );
}
