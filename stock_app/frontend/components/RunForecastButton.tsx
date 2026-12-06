import { Alert, ApiError, Button, errorText } from "@shared/index";

import { isActive, useStartRun, useSummary } from "../api";
import { useBranch } from "../context";

/** The "Run forecast now" button. Busy while any forecast of the store is going. */
export function RunForecastButton() {
  const branch = useBranch();
  const summary = useSummary(branch);
  const start = useStartRun();
  const busy =
    start.isPending || isActive(summary.data?.running) || isActive(summary.data?.last_run);
  const conflict = start.error instanceof ApiError && start.error.status === 409;

  return (
    <div className="space-y-3 text-left">
      <Button loading={busy} onClick={() => start.mutate()}>
        {busy ? "Forecast running..." : "Run forecast now"}
      </Button>
      {start.isError && (
        <Alert tone={conflict ? "warning" : "error"}>{errorText(start.error)}</Alert>
      )}
    </div>
  );
}
