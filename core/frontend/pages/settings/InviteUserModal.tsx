import { useId, useState, type FormEvent } from "react";

import { Alert, Button, Input, Modal, Select } from "@shared/index";

import { useInviteUser } from "../../api/store";
import type { Role } from "../../types";

interface InviteUserModalProps {
  open: boolean;
  onClose: () => void;
  onInvited: (email: string) => void;
}

export function InviteUserModal({ open, onClose, onInvited }: InviteUserModalProps) {
  const formId = useId();
  const invite = useInviteUser();
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState<Role>("staff");

  function close() {
    invite.reset();
    setEmail("");
    setFullName("");
    setRole("staff");
    onClose();
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    invite.mutate(
      { email: email.trim(), full_name: fullName.trim(), role },
      {
        onSuccess: (user) => {
          onInvited(user.email);
          close();
        },
      },
    );
  }

  return (
    <Modal
      open={open}
      onClose={close}
      title="Invite user"
      footer={
        <>
          <Button variant="secondary" onClick={close}>
            Cancel
          </Button>
          <Button
            type="submit"
            form={formId}
            loading={invite.isPending}
            disabled={!email.trim() || !fullName.trim()}
          >
            Send invite
          </Button>
        </>
      }
    >
      <form id={formId} onSubmit={handleSubmit} className="space-y-4">
        <p className="text-sm text-slate-600">
          We email them a link to set their password. After that, choose what they can open with
          Edit access.
        </p>
        {invite.isError && <Alert tone="error">{invite.error.message}</Alert>}
        <Input
          label="Email"
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <Input
          label="Full name"
          required
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
        />
        <Select
          label="Role"
          value={role}
          onChange={(e) => setRole(e.target.value as Role)}
          hint="Store Admins can change settings, users and access."
          options={[
            { value: "staff", label: "Staff" },
            { value: "store_admin", label: "Store Admin" },
          ]}
        />
      </form>
    </Modal>
  );
}
