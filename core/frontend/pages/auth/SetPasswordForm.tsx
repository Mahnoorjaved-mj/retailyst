import { useState, type FormEvent } from "react";

import { Alert, Button, Input } from "@shared/index";

const MIN_LENGTH = 8;

interface SetPasswordFormProps {
  submitLabel: string;
  onSubmit: (password: string) => Promise<void>;
}

/** New password + confirm. Checks the length and that both match before sending. */
export function SetPasswordForm({ submitLabel, onSubmit }: SetPasswordFormProps) {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const tooShort = password.length > 0 && password.length < MIN_LENGTH;
  const mismatch = confirm.length > 0 && confirm !== password;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (password.length < MIN_LENGTH || password !== confirm) return;
    setError(null);
    setSubmitting(true);
    try {
      await onSubmit(password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      {error && <Alert tone="error">{error}</Alert>}
      <Input
        label="New password"
        type="password"
        autoComplete="new-password"
        required
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        hint={`At least ${MIN_LENGTH} characters.`}
        error={tooShort ? `Use at least ${MIN_LENGTH} characters.` : undefined}
      />
      <Input
        label="Confirm password"
        type="password"
        autoComplete="new-password"
        required
        value={confirm}
        onChange={(e) => setConfirm(e.target.value)}
        error={mismatch ? "The two passwords do not match." : undefined}
      />
      <Button
        type="submit"
        className="w-full"
        loading={submitting}
        disabled={password.length < MIN_LENGTH || password !== confirm}
      >
        {submitLabel}
      </Button>
    </form>
  );
}
