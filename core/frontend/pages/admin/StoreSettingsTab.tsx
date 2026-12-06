import { useState } from "react";

import { Alert, Button, Card, Modal } from "@shared/index";

import { useSetStoreStatus, useUpdateStore } from "../../api/admin";
import { storeSettingsOf } from "../../components/options";
import { StoreForm } from "../../components/StoreForm";
import type { StoreDetail } from "../../types";

export function StoreSettingsTab({ store }: { store: StoreDetail }) {
  const update = useUpdateStore(store.id);

  return (
    <div className="space-y-4">
      <Card title="Store settings">
        <div className="space-y-4">
          {update.isError && <Alert tone="error">{update.error.message}</Alert>}
          {update.isSuccess && <Alert tone="success">Settings saved.</Alert>}
          <StoreForm
            key={store.id}
            initial={storeSettingsOf(store)}
            submitLabel="Save settings"
            submitting={update.isPending}
            onSubmit={(values) => update.mutate(values)}
          />
        </div>
      </Card>
      <StatusCard store={store} />
    </div>
  );
}

function StatusCard({ store }: { store: StoreDetail }) {
  const [confirming, setConfirming] = useState(false);
  const setStatus = useSetStoreStatus(store.id);
  const suspended = store.status === "suspended";

  function close() {
    setStatus.reset();
    setConfirming(false);
  }

  return (
    <Card title={suspended ? "This store is suspended" : "Suspend store"}>
      <p className="mb-4 text-sm text-slate-600">
        {suspended
          ? "Nobody in this store can log in. Reactivate it to let them back in. Their data is kept."
          : "Suspending stops everyone in this store from logging in. Their data is kept."}
      </p>
      <Button variant={suspended ? "primary" : "danger"} onClick={() => setConfirming(true)}>
        {suspended ? "Reactivate store" : "Suspend store"}
      </Button>

      <Modal
        open={confirming}
        onClose={close}
        title={suspended ? "Reactivate this store?" : "Suspend this store?"}
        footer={
          <>
            <Button variant="secondary" onClick={close}>
              Cancel
            </Button>
            <Button
              variant={suspended ? "primary" : "danger"}
              loading={setStatus.isPending}
              onClick={() =>
                setStatus.mutate(suspended ? "reactivate" : "suspend", { onSuccess: close })
              }
            >
              {suspended ? "Reactivate" : "Suspend"}
            </Button>
          </>
        }
      >
        <div className="space-y-3 text-sm text-slate-700">
          {setStatus.isError && <Alert tone="error">{setStatus.error.message}</Alert>}
          <p>
            {suspended
              ? `Users of ${store.name} will be able to log in again.`
              : `Users of ${store.name} will be logged out and cannot log in until you reactivate the store.`}
          </p>
        </div>
      </Modal>
    </Card>
  );
}
