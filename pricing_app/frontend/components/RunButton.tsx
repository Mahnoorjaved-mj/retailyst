import { Alert, ApiError, Button, errorText } from "@shared/index";

import { isActive, useStartRun, useSummary } from "../api";

/** "Run pricing now". Busy while any run of the store is going. */
export function RunButton() {
  const summary = useSummary();
  const start = useStartRun();
  const busy =
    start.isPending || isActive(summary.data?.running) || isActive(summary.data?.last_run);
  const conflict = start.error instanceof ApiError && start.error.status === 409;

  return (
    <div className="space-y-3 text-left">
      <Button loading={busy} onClick={() => start.mutate()}>
        {busy ? "Pricing run going..." : "Run pricing now"}
      </Button>
      {start.isError && (
        <Alert tone={conflict ? "warning" : "error"}>{errorText(start.error)}</Alert>
      )}
    </div>
  );
}
