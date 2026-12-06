import { Alert, Card, ErrorState, LoadingState, PageHeader } from "@shared/index";

import { useMyStore, useUpdateMyStore } from "../../api/store";
import { storeSettingsOf } from "../../components/options";
import { StoreForm } from "../../components/StoreForm";

export default function StoreSettingsPage() {
  const store = useMyStore();
  const update = useUpdateMyStore();

  return (
    <>
      <PageHeader
        title="Store settings"
        description="These settings are used when we read your files and show reports."
      />
      {store.isPending && <LoadingState />}
      {store.isError && <ErrorState message={store.error.message} onRetry={store.refetch} />}
      {store.isSuccess && (
        <Card className="max-w-3xl">
          <div className="space-y-4">
            {update.isError && <Alert tone="error">{update.error.message}</Alert>}
            {update.isSuccess && <Alert tone="success">Settings saved.</Alert>}
            <StoreForm
              key={store.data.id}
              initial={storeSettingsOf(store.data)}
              submitLabel="Save settings"
              submitting={update.isPending}
              onSubmit={(values) => update.mutate(values)}
            />
          </div>
        </Card>
      )}
    </>
  );
}
