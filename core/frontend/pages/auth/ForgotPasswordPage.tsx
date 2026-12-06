import { useState, type FormEvent } from "react";
import { Link } from "react-router";

import { Alert, api, Button, errorText, Input } from "@shared/index";

import type { MessageResponse } from "../../types";
import { AuthShell } from "./AuthShell";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const result = await api<MessageResponse>("/api/v1/auth/forgot-password", {
        method: "POST",
        json: { email },
        auth: false,
      });
      setMessage(result.message);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell title="Forgot your password?">
      {message ? (
        <Alert tone="success">{message}</Alert>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <p className="text-sm text-slate-600">
            Type your email. If it belongs to an account, we will send you a link to choose a new
            password.
          </p>
          {error && <Alert tone="error">{error}</Alert>}
          <Input
            label="Email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <Button type="submit" className="w-full" loading={submitting} disabled={!email}>
            Send link
          </Button>
        </form>
      )}
      <p className="text-center text-sm">
        <Link to="/login" className="font-medium text-brand-700 hover:underline">
          Back to log in
        </Link>
      </p>
    </AuthShell>
  );
}
