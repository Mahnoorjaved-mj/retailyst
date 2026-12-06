import { useState } from "react";

import {
  Button,
  ErrorState,
  formatDateTime,
  Input,
  LoadingState,
  Select,
  Table,
} from "@shared/index";

import { useAuditLog, useStores } from "../api/admin";
import type { AuditLogEntry } from "../types";

const PAGE_SIZE = 100;

interface AuditLogViewProps {
  /** Show only this store. When left out, a store filter is shown. */
  storeId?: string;
}

/** Audit log table with date, store and action filters. */
export function AuditLogView({ storeId }: AuditLogViewProps) {
  const [store, setStore] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [action, setAction] = useState("");
  const [offset, setOffset] = useState(0);

  const stores = useStores();
  const storeNames = new Map((stores.data ?? []).map((s) => [s.id, s.name]));
  const log = useAuditLog({
    store_id: storeId ?? (store || undefined),
    date_from: dateFrom || undefined,
    date_to: dateTo || undefined,
    action: action.trim() || undefined,
    limit: PAGE_SIZE,
    offset,
  });

  function update(setter: (value: string) => void) {
    return (value: string) => {
      setter(value);
      setOffset(0);
    };
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {!storeId && (
          <Select
            label="Store"
            value={store}
            onChange={(e) => update(setStore)(e.target.value)}
            options={[
              { value: "", label: "All stores" },
              ...(stores.data ?? []).map((s) => ({ value: s.id, label: s.name })),
            ]}
          />
        )}
        <Input
          label="From"
          type="date"
          value={dateFrom}
          onChange={(e) => update(setDateFrom)(e.target.value)}
        />
        <Input
          label="To"
          type="date"
          value={dateTo}
          onChange={(e) => update(setDateTo)(e.target.value)}
        />
        <Input
          label="Action"
          placeholder="For example user or data.upload"
          value={action}
          onChange={(e) => update(setAction)(e.target.value)}
        />
      </div>

      {log.isPending && <LoadingState />}
      {log.isError && <ErrorState message={log.error.message} onRetry={() => log.refetch()} />}
      {log.isSuccess && (
        <>
          <Table
            caption="Audit log"
            headers={["Date", ...(storeId ? [] : ["Store"]), "User", "Action", "Details"]}
            isEmpty={log.data.length === 0}
            emptyMessage="No entries match these filters."
          >
            {log.data.map((entry) => (
              <tr key={entry.id}>
                <td className="whitespace-nowrap">{formatDateTime(entry.created_at)}</td>
                {!storeId && (
                  <td>{entry.store_id ? (storeNames.get(entry.store_id) ?? "Unknown") : "-"}</td>
                )}
                <td>{entry.user_email ?? "System"}</td>
                <td className="font-mono text-xs whitespace-nowrap">{entry.action}</td>
                <td>
                  <Details entry={entry} />
                </td>
              </tr>
            ))}
          </Table>
          {(offset > 0 || log.data.length === PAGE_SIZE) && (
            <div className="flex justify-end gap-2">
              <Button
                variant="secondary"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
              >
                Newer
              </Button>
              <Button
                variant="secondary"
                disabled={log.data.length < PAGE_SIZE}
                onClick={() => setOffset(offset + PAGE_SIZE)}
              >
                Older
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function Details({ entry }: { entry: AuditLogEntry }) {
  const details = entry.details ?? {};
  if (Object.keys(details).length === 0) return <span className="text-slate-400">-</span>;
  const text = JSON.stringify(details);
  return (
    <code
      title={JSON.stringify(details, null, 2)}
      className="block max-w-md truncate rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-700"
    >
      {text}
    </code>
  );
}
