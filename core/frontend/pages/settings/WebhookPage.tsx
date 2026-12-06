import { useState } from "react";

import {
  Alert,
  API_URL,
  Badge,
  Button,
  Card,
  ErrorState,
  LoadingState,
  Modal,
  PageHeader,
  formatDateTime,
} from "@shared/index";

import {
  useRetryWebhookEvent,
  useRotateWebhookKey,
  useSendTestSale,
  useWebhookStatus,
} from "../../api/store";
import type { WebhookEvent, WebhookKeyCreated, WebhookStatus } from "../../types";

/** "2 minutes ago", "3 hours ago", "5 days ago". */
function timeAgo(iso: string): string {
  const minutes = Math.round((Date.now() - new Date(iso).getTime()) / 60_000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? "" : "s"} ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `${hours} hour${hours === 1 ? "" : "s"} ago`;
  return `${Math.round(hours / 24)} days ago`;
}

export default function WebhookPage() {
  const status = useWebhookStatus();
  const rotate = useRotateWebhookKey();
  const [created, setCreated] = useState<WebhookKeyCreated | null>(null);
  const [confirmRotate, setConfirmRotate] = useState(false);

  async function makeKey() {
    setConfirmRotate(false);
    setCreated(await rotate.mutateAsync());
  }

  return (
    <>
      <PageHeader
        title="POS webhook"
        description="Let your POS send each sale to Retailyst as it happens."
      />
      {status.isPending && <LoadingState />}
      {status.isError && <ErrorState message={status.error.message} onRetry={status.refetch} />}
      {status.isSuccess && !status.data.enabled && (
        <Alert tone="warning">
          The POS webhook is not set up on this server. Ask your team to set WEBHOOK_SIGNING_SECRET
          (see INTEGRATIONS.md).
        </Alert>
      )}
      {status.isSuccess && status.data.enabled && (
        <div className="space-y-6">
          <ConnectionCard
            status={status.data}
            onMakeKey={() => (status.data.key ? setConfirmRotate(true) : makeKey())}
            making={rotate.isPending}
          />
          {rotate.isError && <Alert tone="error">{rotate.error.message}</Alert>}
          <ProblemsCard problems={status.data.problems} />
        </div>
      )}

      <Modal
        open={confirmRotate}
        onClose={() => setConfirmRotate(false)}
        title="Rotate key?"
        footer={
          <>
            <Button variant="secondary" onClick={() => setConfirmRotate(false)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={makeKey} loading={rotate.isPending}>
              Rotate key
            </Button>
          </>
        }
      >
        <p className="text-sm text-slate-700">
          A new key is made and the old key stops working at once. Your POS will stop sending sales
          until it uses the new key.
        </p>
      </Modal>

      <Modal
        open={created !== null}
        onClose={() => setCreated(null)}
        title="Your new key"
        size="lg"
        footer={<Button onClick={() => setCreated(null)}>I have saved it</Button>}
      >
        {created && <CreatedKey created={created} />}
      </Modal>
    </>
  );
}

function ConnectionCard({
  status,
  onMakeKey,
  making,
}: {
  status: WebhookStatus;
  onMakeKey: () => void;
  making: boolean;
}) {
  const test = useSendTestSale();
  let badge = <Badge tone="gray">No key yet</Badge>;
  if (status.key && status.connected) badge = <Badge tone="green">Connected</Badge>;
  else if (status.key) badge = <Badge tone="amber">Waiting for the first sale</Badge>;

  return (
    <Card
      title={<span className="flex items-center gap-3">Connection {badge}</span>}
      actions={
        <div className="flex gap-2">
          {status.key && (
            <Button variant="secondary" onClick={() => test.mutate()} loading={test.isPending}>
              Send test sale
            </Button>
          )}
          <Button onClick={onMakeKey} loading={making}>
            {status.key ? "Rotate key" : "Create key"}
          </Button>
        </div>
      }
    >
      <dl className="grid gap-4 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-slate-500">Last sale received</dt>
          <dd className="font-medium">
            {status.last_sale_at ? timeAgo(status.last_sale_at) : "None yet"}
          </dd>
        </div>
        <div>
          <dt className="text-slate-500">Requests today</dt>
          <dd className="font-medium">{status.events_today}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Key ID</dt>
          <dd className="font-mono text-xs break-all">{status.key?.key_id ?? "—"}</dd>
        </div>
      </dl>
      <p className="mt-4 text-sm text-slate-600">
        Endpoint:{" "}
        <code className="rounded bg-slate-100 px-1">{`${API_URL}${status.endpoint}`}</code>
      </p>
      {test.isSuccess && (
        <div className="mt-4">
          <Alert tone={test.data.rejected.length ? "error" : "success"}>
            {test.data.rejected.length
              ? `Test sale rejected: ${test.data.rejected[0].reasons.join(" ")}`
              : "Test sale passed all checks. Nothing was saved."}
          </Alert>
        </div>
      )}
      {test.isError && (
        <div className="mt-4">
          <Alert tone="error">{test.error.message}</Alert>
        </div>
      )}
    </Card>
  );
}

function ProblemsCard({ problems }: { problems: WebhookEvent[] }) {
  const retry = useRetryWebhookEvent();
  return (
    <Card title="Problems">
      {problems.length === 0 ? (
        <p className="text-sm text-slate-600">No failed or rejected sales. All good.</p>
      ) : (
        <ul className="divide-y divide-slate-100 text-sm">
          {problems.map((event) => (
            <li key={event.id} className="flex flex-wrap items-start justify-between gap-3 py-3">
              <div>
                <p className="font-medium">
                  {formatDateTime(event.received_at)} ·{" "}
                  {event.status === "failed" ? (
                    <Badge tone="red">Failed</Badge>
                  ) : (
                    <Badge tone="amber">Rejected bills</Badge>
                  )}
                </p>
                {event.error && <p className="mt-1 text-red-700">{event.error}</p>}
                {event.rejected.map((bill) => (
                  <p key={bill.bill_no} className="mt-1 text-slate-700">
                    <span className="font-mono">{bill.bill_no}</span>: {bill.reasons.join(" ")}
                  </p>
                ))}
              </div>
              {event.status === "failed" && (
                <Button
                  variant="secondary"
                  onClick={() => retry.mutate(event.id)}
                  loading={retry.isPending && retry.variables === event.id}
                >
                  Retry
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function CreatedKey({ created }: { created: WebhookKeyCreated }) {
  const rows: [string, string][] = [
    ["Endpoint", `${API_URL}${created.endpoint}`],
    ["Key ID (header X-Retailyst-Key-Id)", created.key_id],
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
        Give these to the company that runs your POS, with the guide in core/docs/pos-webhook.md.
        Test it with tools/pos_simulator.py.
      </p>
    </div>
  );
}
