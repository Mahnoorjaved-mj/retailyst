import { useQuery } from "@tanstack/react-query";

import { api } from "../lib/api";
import type { AppInfo } from "../lib/apps";
import { Card } from "./Card";
import { PageHeader } from "./PageHeader";
import { Spinner } from "./Spinner";

interface AppPlaceholderProps {
  app: AppInfo;
  plannedFeatures: string[];
  phase: string;
}

/** Temporary page for an app that is not built yet. It also checks the app's API is reachable. */
export function AppPlaceholder({ app, plannedFeatures, phase }: AppPlaceholderProps) {
  const ping = useQuery({
    queryKey: [app.key, "ping"],
    queryFn: () => api<{ status: string }>(`/api/v1/${app.key}/ping`),
  });

  return (
    <>
      <PageHeader title={app.name} tagline={app.tagline} description={app.description} />
      <div className="grid gap-4 md:grid-cols-2">
        <Card title="Coming soon">
          <p className="mb-3 text-sm text-slate-600">This app is planned for {phase}.</p>
          <ul className="list-inside list-disc space-y-1 text-sm text-slate-700">
            {plannedFeatures.map((feature) => (
              <li key={feature}>{feature}</li>
            ))}
          </ul>
        </Card>
        <Card title="Connection">
          {ping.isPending && <Spinner size="sm" label="Checking connection" />}
          {ping.isError && (
            <p className="text-sm text-red-600">API not reachable: {ping.error.message}</p>
          )}
          {ping.isSuccess && (
            <p className="text-sm text-green-700">
              API <code className="rounded bg-slate-100 px-1">/api/v1/{app.key}</code> is connected.
            </p>
          )}
        </Card>
      </div>
    </>
  );
}
