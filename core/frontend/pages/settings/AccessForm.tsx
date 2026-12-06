import { useState, type FormEvent } from "react";

import { Alert, Button, Card, Checkbox, Switch } from "@shared/index";

import { useSaveUserAccess } from "../../api/store";
import { APPS } from "../../apps";
import type { Branch, UserAccess, UserAccessInput } from "../../types";

interface AccessFormProps {
  userId: string;
  access: UserAccess;
  branches: Branch[];
}

function toggle(list: string[], value: string, on: boolean): string[] {
  return on ? [...new Set([...list, value])] : list.filter((item) => item !== value);
}

export function AccessForm({ userId, access, branches }: AccessFormProps) {
  const save = useSaveUserAccess(userId);
  const locked = access.role === "store_admin";
  const [values, setValues] = useState<UserAccessInput>({
    apps: access.apps,
    branch_ids: access.branch_ids,
    can_upload: access.can_upload,
    can_use_whatsapp: access.can_use_whatsapp,
    can_approve: access.can_approve,
  });

  function set<K extends keyof UserAccessInput>(key: K, value: UserAccessInput[K]) {
    save.reset();
    setValues((current) => ({ ...current, [key]: value }));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    save.mutate(values);
  }

  return (
    <form onSubmit={handleSubmit} className="max-w-3xl space-y-4">
      {access.note && <Alert tone="info">{access.note}</Alert>}
      {save.isError && <Alert tone="error">{save.error.message}</Alert>}
      {save.isSuccess && <Alert tone="success">Access saved.</Alert>}

      <fieldset disabled={locked} className="space-y-4">
        <Card title="Apps">
          <div className="grid gap-3 sm:grid-cols-2">
            {APPS.map((app) => (
              <Checkbox
                key={app.key}
                label={app.name}
                description={app.description}
                checked={locked || values.apps.includes(app.key)}
                onChange={(e) => set("apps", toggle(values.apps, app.key, e.target.checked))}
              />
            ))}
          </div>
        </Card>

        <Card title="Branches">
          {branches.length === 0 ? (
            <p className="text-sm text-slate-500">
              Your store has no branches yet. Add them on the Branches page.
            </p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {branches.map((branch) => (
                <Checkbox
                  key={branch.id}
                  label={`${branch.name} (${branch.code})`}
                  checked={locked || values.branch_ids.includes(branch.id)}
                  onChange={(e) =>
                    set("branch_ids", toggle(values.branch_ids, branch.id, e.target.checked))
                  }
                />
              ))}
            </div>
          )}
        </Card>

        <Card title="Permissions">
          <div className="space-y-4">
            <Switch
              label="Can upload data"
              description="Upload files, delete uploads and merge products."
              checked={locked || values.can_upload}
              disabled={locked}
              onChange={(on) => set("can_upload", on)}
            />
            <Switch
              label="Can use WhatsApp"
              description="Ask questions and get reports on WhatsApp."
              checked={locked || values.can_use_whatsapp}
              disabled={locked}
              onChange={(on) => set("can_use_whatsapp", on)}
            />
            <Switch
              label="Can approve price changes"
              description="Approve or reject suggested prices."
              checked={locked || values.can_approve}
              disabled={locked}
              onChange={(on) => set("can_approve", on)}
            />
          </div>
        </Card>
      </fieldset>

      {!locked && (
        <Button type="submit" loading={save.isPending}>
          Save access
        </Button>
      )}
    </form>
  );
}
