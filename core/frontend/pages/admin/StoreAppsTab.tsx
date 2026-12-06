import { Alert, Card, ErrorState, LoadingState, Switch } from "@shared/index";

import { useSetSwitch, useStoreApps } from "../../api/admin";

export function StoreAppsTab({ storeId }: { storeId: string }) {
  const apps = useStoreApps(storeId);
  const setSwitch = useSetSwitch(storeId);

  if (apps.isPending) return <LoadingState />;
  if (apps.isError) return <ErrorState message={apps.error.message} onRetry={apps.refetch} />;

  const busy = setSwitch.isPending;
  return (
    <div className="space-y-4">
      <p className="text-sm text-slate-600">
        Turn apps and their features on or off for this store. A feature only works when its app is
        on.
      </p>
      {setSwitch.isError && <Alert tone="error">{setSwitch.error.message}</Alert>}
      <div className="grid gap-4 lg:grid-cols-2">
        {apps.data.map((app) => (
          <Card key={app.key}>
            <Switch
              label={app.label}
              description={app.enabled ? "On for this store" : "Off for this store"}
              checked={app.enabled}
              disabled={busy}
              onChange={(enabled) => setSwitch.mutate({ type: "app", key: app.key, enabled })}
            />
            {app.features.length > 0 && (
              <div className="mt-4 space-y-3 border-t border-slate-100 pt-4">
                {app.features.map((feature) => (
                  <Switch
                    key={feature.key}
                    label={feature.label}
                    checked={feature.enabled}
                    disabled={busy || !app.enabled}
                    onChange={(enabled) =>
                      setSwitch.mutate({ type: "feature", key: feature.key, enabled })
                    }
                  />
                ))}
              </div>
            )}
          </Card>
        ))}
      </div>
    </div>
  );
}
