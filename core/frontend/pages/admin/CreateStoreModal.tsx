import { useId } from "react";
import { useNavigate } from "react-router";

import { Alert, Button, Modal } from "@shared/index";

import { useCreateStore } from "../../api/admin";
import { StoreForm } from "../../components/StoreForm";

export function CreateStoreModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const formId = useId();
  const create = useCreateStore();
  const navigate = useNavigate();

  function close() {
    create.reset();
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={close}
      title="Create store"
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={close}>
            Cancel
          </Button>
          <Button type="submit" form={formId} loading={create.isPending}>
            Create store
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {create.isError && <Alert tone="error">{create.error.message}</Alert>}
        <StoreForm
          id={formId}
          onSubmit={(values) =>
            create.mutate(values, {
              onSuccess: (store) => {
                close();
                navigate(`/admin/stores/${store.id}`);
              },
            })
          }
        />
      </div>
    </Modal>
  );
}
