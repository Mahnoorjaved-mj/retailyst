import { useState } from "react";
import { Link } from "react-router";

import { Alert, Button, ErrorState, LoadingState, Modal, PageHeader, Table } from "@shared/index";

import { useDeactivateUser, useResendInvite, useStoreUsersList } from "../../api/store";
import { useMe } from "../../auth/AuthProvider";
import { ROLE_LABELS } from "../../components/options";
import { UserStatusBadge } from "../../components/StatusBadges";
import type { StoreUser } from "../../types";
import { InviteUserModal } from "./InviteUserModal";

export default function UsersPage() {
  const me = useMe();
  const users = useStoreUsersList();
  const resend = useResendInvite();
  const [inviting, setInviting] = useState(false);
  const [deactivating, setDeactivating] = useState<StoreUser | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function resendInvite(user: StoreUser) {
    setNotice(null);
    resend.mutate(user.id, {
      onSuccess: (result) => setNotice(`${result.message} (${user.email})`),
    });
  }

  return (
    <>
      <PageHeader
        title="Users"
        description="People in your store and what they can open."
        actions={<Button onClick={() => setInviting(true)}>Invite user</Button>}
      />
      <div className="mb-4 space-y-2">
        {notice && <Alert tone="success">{notice}</Alert>}
        {resend.isError && <Alert tone="error">{resend.error.message}</Alert>}
      </div>

      {users.isPending && <LoadingState />}
      {users.isError && <ErrorState message={users.error.message} onRetry={users.refetch} />}
      {users.isSuccess && (
        <Table
          caption="Users"
          headers={["Name", "Email", "Role", "Status", ""]}
          isEmpty={users.data.length === 0}
          emptyMessage="No users yet."
        >
          {users.data.map((user) => (
            <tr key={user.id}>
              <td className="font-medium text-slate-900">
                {user.full_name}
                {user.id === me.id && <span className="ml-1 text-xs text-slate-500">(you)</span>}
              </td>
              <td>{user.email}</td>
              <td>{ROLE_LABELS[user.role]}</td>
              <td>
                <UserStatusBadge status={user.status} />
              </td>
              <td>
                <div className="flex flex-wrap justify-end gap-1">
                  <Link
                    to={`/settings/users/${user.id}/access`}
                    className="rounded-md px-3 py-2 text-sm font-medium text-brand-700 hover:bg-brand-50"
                  >
                    Edit access
                  </Link>
                  {user.status === "invited" && (
                    <Button
                      variant="ghost"
                      loading={resend.isPending && resend.variables === user.id}
                      onClick={() => resendInvite(user)}
                    >
                      Resend invite
                    </Button>
                  )}
                  {user.id !== me.id && user.status !== "inactive" && (
                    <Button variant="ghost" onClick={() => setDeactivating(user)}>
                      Deactivate
                    </Button>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </Table>
      )}

      <InviteUserModal
        open={inviting}
        onClose={() => setInviting(false)}
        onInvited={(email) => setNotice(`Invite sent to ${email}.`)}
      />
      <DeactivateModal user={deactivating} onClose={() => setDeactivating(null)} />
    </>
  );
}

function DeactivateModal({ user, onClose }: { user: StoreUser | null; onClose: () => void }) {
  const deactivate = useDeactivateUser();

  function close() {
    deactivate.reset();
    onClose();
  }

  return (
    <Modal
      open={user !== null}
      onClose={close}
      title="Deactivate user?"
      footer={
        <>
          <Button variant="secondary" onClick={close}>
            Cancel
          </Button>
          <Button
            variant="danger"
            loading={deactivate.isPending}
            onClick={() => user && deactivate.mutate(user.id, { onSuccess: close })}
          >
            Deactivate
          </Button>
        </>
      }
    >
      <div className="space-y-3 text-sm text-slate-700">
        {deactivate.isError && <Alert tone="error">{deactivate.error.message}</Alert>}
        <p>
          {user?.full_name} ({user?.email}) will not be able to log in any more. Data they uploaded
          stays.
        </p>
      </div>
    </Modal>
  );
}
