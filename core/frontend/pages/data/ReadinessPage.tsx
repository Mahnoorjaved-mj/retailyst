import { Link } from "react-router";

import { Badge, Card, EmptyState, ErrorState, LoadingState, PageHeader } from "@shared/index";

import { useReadiness } from "../../api/data";
import { useMe } from "../../auth/AuthProvider";
import type { Readiness } from "../../types";

export default function ReadinessPage() {
  const me = useMe();
  const readiness = useReadiness();

  return (
    <>
      <PageHeader
        title="Data readiness"
        description="What each app needs from your data before it can show results."
      />
      {readiness.isPending && <LoadingState />}
      {readiness.isError && (
        <ErrorState message={readiness.error.message} onRetry={readiness.refetch} />
      )}
      {readiness.isSuccess &&
        (readiness.data.length === 0 ? (
          <EmptyState title="Nothing to check yet" />
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {readiness.data.map((item) => (
              <ReadinessCard key={item.app} item={item} />
            ))}
          </div>
        ))}
      {me.permissions.can_upload && (
        <p className="mt-6 text-sm text-slate-600">
          Missing something?{" "}
          <Link to="/data/upload" className="font-medium text-brand-700 hover:underline">
            Upload more data
          </Link>
        </p>
      )}
    </>
  );
}

function ReadinessCard({ item }: { item: Readiness }) {
  let badge = <Badge tone="amber">Not ready</Badge>;
  if (!item.enabled) badge = <Badge tone="gray">Turned off</Badge>;
  else if (item.ready) badge = <Badge tone="green">Ready</Badge>;

  return (
    <Card title={item.label} actions={badge}>
      {!item.enabled ? (
        <p className="text-sm text-slate-500">Turned off for your store.</p>
      ) : item.ready ? (
        <p className="text-sm text-slate-600">This app has the data it needs.</p>
      ) : (
        <>
          <p className="mb-2 text-sm text-slate-600">Still needed:</p>
          <ul className="list-inside list-disc space-y-1 text-sm text-slate-700">
            {item.missing.map((missing) => (
              <li key={missing}>{missing}</li>
            ))}
          </ul>
        </>
      )}
    </Card>
  );
}
