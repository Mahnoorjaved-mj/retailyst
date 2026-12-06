import { useState, type FormEvent } from "react";

import {
  Alert,
  API_URL,
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Input,
  LoadingState,
  Modal,
  PageHeader,
  Table,
  formatDateTime,
} from "@shared/index";

import { useCreateWebhookKey, useRevokeWebhookKey, useWebhookKeys } from "../../api/store";
import type { WebhookKey, WebhookKeyCreated } from "../../types";

export default function WebhookPage() {
  const keys = useWebhookKeys();
  const create = useCreateWebhookKey();
  const revoke = useRevokeWebhookKey();
  const [label, setLabel] = useState("");
  const [created, setCreated] = useState<WebhookKeyCreated | null>(null);
  const [revoking, setRevoking] = useState<WebhookKey | null>(null);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const key = await create.mutateAsync(label.trim());
    setCreated(key);
    setLabel("");
  }

  return (
    <>
      <PageHeader
        title="POS webhook"
        description="Let your POS send each sale to Retailyst as it happens."
      />

      <Card title="New key" className="mb-6">
        <form onSubmit={handleCreate} className="flex flex-wrap items-end gap-3">
          <Input
            label="Name"
            placeholder="For example: Main POS"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            className="min-w-64 flex-1"
            required
          />
          <Button type="submit" loading={create.isPending} disabled={!label.trim()}>
            Create key
          </Button>
        </form>
        {create.isError && (
          <div className="mt-3">
            <Alert tone="error">{create.error.message}</Alert>
          </div>
        )}
      </Card>

      {keys.isPending && <LoadingState />}
      {keys.isError && <ErrorState message={keys.error.message} onRetry={keys.refetch} />}
      {keys.isSuccess &&
        (keys.data.length === 0 ? (
          <EmptyState
            title="No keys yet"
            message="Create a key and give it to the company that runs your POS."
          />
        ) : (
          <Table caption="Webhook keys" headers={["Name", "Key ID", "Status", "Last used", ""]}>
            {keys.data.map((key) => (
              <tr key={key.id}>
                <td>{key.label}</td>
                <td className="font-mono text-xs">{key.key_id}</td>
                <td>
                  {key.revoked_at ? (
                    <Badge tone="gray">Revoked</Badge>
                  ) : (
                    <Badge tone="green">Active</Badge>
                  )}
                </td>
                <td>{key.last_used_at ? formatDateTime(key.last_used_at) : "Never"}</td>
                <td className="text-right">
                  {!key.revoked_at && (
                    <Button variant="ghost" onClick={() => setRevoking(key)}>
                      Revoke
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </Table>
        ))}

      <Modal
        open={created !== null}
        onClose={() => setCreated(null)}
        title="Key created"
        size="lg"
        footer={<Button onClick={() => setCreated(null)}>I have saved it</Button>}
      >
        {created && <CreatedKey created={created} />}
      </Modal>

      <Modal
        open={revoking !== null}
        onClose={() => setRevoking(null)}
        title="Revoke key?"
        footer={
          <>
            <Button variant="secondary" onClick={() => setRevoking(null)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              loading={revoke.isPending}
              onClick={async () => {
                if (revoking) await revoke.mutateAsync(revoking.id);
                setRevoking(null);
              }}
            >
              Revoke
            </Button>
          </>
        }
      >
        <p className="text-sm text-slate-700">
          The POS using <strong>{revoking?.label}</strong> will stop sending sales at once. This
          cannot be undone; create a new key if you need one.
        </p>
      </Modal>
    </>
  );
}

function CreatedKey({ created }: { created: WebhookKeyCreated }) {
  const rows: [string, string][] = [
    ["Endpoint", `${API_URL}${created.endpoint}`],
    ["Key ID (header X-Retailyst-Key)", created.key_id],
    ["Secret", created.secret],
  ];
  return (
    <div className="space-y-4 text-sm">
      <Alert tone="warning">
        Copy the secret now. It is shown only once. Keep it private, like a password.
      </Alert>
      <dl className="space-y-3">
        {rows.map(([name, value]) => (
          <div key={name}>
            <dt className="font-medium text-slate-700">{name}</dt>
            <dd className="mt-1 rounded bg-slate-100 px-2 py-1 font-mono text-xs break-all">
              {value}
            </dd>
          </div>
        ))}
      </dl>
      <p className="text-slate-600">
        Each request needs the headers X-Retailyst-Timestamp (Unix seconds) and
        X-Retailyst-Signature = sha256=HMAC-SHA256(secret, &quot;timestamp.body&quot;). See the core
        API docs, or test with <code>tools/pos_simulator.py</code>.
      </p>
    </div>
  );
}
