import { useState } from "react";

import { Button, downloadFile, errorText } from "@shared/index";

import { reorderExportPath } from "../api";
import type { ReorderFilters } from "../types";

export function ExportButtons({ branch, filters }: { branch: string; filters: ReorderFilters }) {
  const [busy, setBusy] = useState<"csv" | "xlsx" | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function download(kind: "csv" | "xlsx") {
    setBusy(kind);
    setError(null);
    try {
      await downloadFile(reorderExportPath(branch, filters, kind), `reorder-list.${kind}`);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button variant="secondary" loading={busy === "xlsx"} onClick={() => void download("xlsx")}>
        Export Excel
      </Button>
      <Button variant="secondary" loading={busy === "csv"} onClick={() => void download("csv")}>
        Export CSV
      </Button>
      {error && <span className="text-sm text-red-700">{error}</span>}
    </div>
  );
}
