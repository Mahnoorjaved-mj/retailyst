import { useState } from "react";

import { Alert, ApiError, Button, Select, errorText } from "@shared/index";

import { isActive, useStartRun, useSummary } from "../api";
import { PERIOD_OPTIONS } from "../format";
import type { Period } from "../types";

/** Period picker and the "Run analysis now" button. Busy while any run of the store is going. */
export function RunAnalysisForm({ branch }: { branch: string }) {
  const summary = useSummary(branch);
  const start = useStartRun();
  const [period, setPeriod] = useState<Period>("90d");
  const busy =
    start.isPending || isActive(summary.data?.running) || isActive(summary.data?.last_run);
  const conflict = start.error instanceof ApiError && start.error.status === 409;

  return (
    <div className="space-y-3 text-left">
      <div className="flex flex-wrap items-end gap-3">
        <Select
          label="Period"
          className="w-44"
          options={PERIOD_OPTIONS}
          value={period}
          disabled={busy}
          onChange={(event) => setPeriod(event.target.value as Period)}
        />
        <Button
          loading={busy}
          onClick={() => start.mutate({ period, mode: "all", branch_id: branch || null })}
        >
          {busy ? "Analysis running..." : "Run analysis now"}
        </Button>
      </div>
      {start.isError && (
        <Alert tone={conflict ? "warning" : "error"}>{errorText(start.error)}</Alert>
      )}
    </div>
  );
}
