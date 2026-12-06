import { useState, type FormEvent } from "react";

import { Alert, Button, Card, ErrorState, Input, LoadingState, Table } from "@shared/index";

import { useInviteStoreAdmin, useStoreUsers } from "../../api/admin";
import { ROLE_LABELS } from "../../components/options";
import { UserStatusBadge } from "../../components/StatusBadges";

export function StoreAdminTab({ storeId }: { storeId: string }) {
  const users = useStoreUsers(storeId);

  return (
    <div className="space-y-4">
      <InviteCard storeId={storeId} />
      {users.isPending && <LoadingState />}
      {users.isError && <ErrorState message={users.error.message} onRetry={users.refetch} />}
      {users.isSuccess && (
        <Table
          caption="Users of this store"
          headers={["Name", "Email", "Role", "Status"]}
          isEmpty={users.data.length === 0}
          emptyMessage="This store has no users yet. Invite a Store Admin above."
        >
          {users.data.map((user) => (
            <tr key={user.id}>
              <td className="font-medium text-slate-900">{user.full_name}</td>
              <td>{user.email}</td>
              <td>{ROLE_LABELS[user.role]}</td>
              <td>
                <UserStatusBadge status={user.status} />
              </td>
            </tr>
          ))}
        </Table>
      )}
    </div>
  );
}

function InviteCard({ storeId }: { storeId: string }) {
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [sentTo, setSentTo] = useState<string | null>(null);
  const invite = useInviteStoreAdmin(storeId);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSentTo(null);
    invite.mutate(
      { email: email.trim(), full_name: fullName.trim() },
      {
        onSuccess: (user) => {
          setSentTo(user.email);
          setEmail("");
          setFullName("");
        },
      },
    );
  }

  return (
    <Card title="Invite a Store Admin">
      <form onSubmit={handleSubmit} className="space-y-4">
        <p className="text-sm text-slate-600">
          We email them a link to set their password. The link works for a limited time.
        </p>
        {invite.isError && <Alert tone="error">{invite.error.message}</Alert>}
        {sentTo && <Alert tone="success">Invite sent to {sentTo}.</Alert>}
        <div className="grid gap-4 sm:grid-cols-2">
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
        </div>
        <Button
          type="submit"
          loading={invite.isPending}
          disabled={!email.trim() || !fullName.trim()}
        >
          Send invite
        </Button>
      </form>
    </Card>
  );
}
