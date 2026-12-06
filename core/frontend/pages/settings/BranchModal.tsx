import { useId, useState, type FormEvent } from "react";

import { Alert, Button, Input, Modal } from "@shared/index";

import { useSaveBranch } from "../../api/store";
import type { Branch } from "../../types";

interface BranchModalProps {
  /** The branch to edit, or null to add a new one. */
  branch: Branch | null;
  open: boolean;
  onClose: () => void;
}

export function BranchModal({ branch, open, onClose }: BranchModalProps) {
  const formId = useId();
  const save = useSaveBranch();

  function close() {
    save.reset();
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={close}
      title={branch ? "Edit branch" : "Add branch"}
      footer={
        <>
          <Button variant="secondary" onClick={close}>
            Cancel
          </Button>
          <Button type="submit" form={formId} loading={save.isPending}>
            Save
          </Button>
        </>
      }
    >
      <BranchForm
        key={branch?.id ?? "new"}
        id={formId}
        branch={branch}
        error={save.isError ? save.error.message : null}
        onSubmit={(values) => save.mutate({ id: branch?.id, ...values }, { onSuccess: close })}
      />
    </Modal>
  );
}

interface BranchFormProps {
  id: string;
  branch: Branch | null;
  error: string | null;
  onSubmit: (values: { code: string; name: string }) => void;
}

function BranchForm({ id, branch, error, onSubmit }: BranchFormProps) {
  const [code, setCode] = useState(branch?.code ?? "");
  const [name, setName] = useState(branch?.name ?? "");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSubmit({ code: code.trim(), name: name.trim() });
  }

  return (
    <form id={id} onSubmit={handleSubmit} className="space-y-4">
      {error && <Alert tone="error">{error}</Alert>}
      <Input
        label="Branch code"
        hint="The branch code must match the code in your POS files."
        required
        value={code}
        onChange={(e) => setCode(e.target.value)}
      />
      <Input label="Branch name" required value={name} onChange={(e) => setName(e.target.value)} />
    </form>
  );
}
