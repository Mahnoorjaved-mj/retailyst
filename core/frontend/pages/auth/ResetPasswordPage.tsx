import { useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";

import { Alert, api } from "@shared/index";

import type { MessageResponse } from "../../types";
import { AuthShell } from "./AuthShell";
import { SetPasswordForm } from "./SetPasswordForm";

export default function ResetPasswordPage() {
  const [params] = useSearchParams();
  const token = params.get("token");
  const [done, setDone] = useState<string | null>(null);

  async function reset(password: string) {
    const result = await api<MessageResponse>("/api/v1/auth/reset-password", {
      method: "POST",
      json: { token, password },
      auth: false,
    });
    setDone(result.message || "Your password has been changed.");
  }

  let body: ReactNode;
  if (done) body = <Alert tone="success">{done} You can now log in with your new password.</Alert>;
  else if (!token)
    body = (
      <Alert tone="error">
        This link is missing its code. Please open the link from your email again.
      </Alert>
    );
  else body = <SetPasswordForm submitLabel="Save new password" onSubmit={reset} />;

  return (
    <AuthShell title="Choose a new password">
      {body}
      <p className="text-center text-sm">
        <Link to="/login" className="font-medium text-brand-700 hover:underline">
          {done ? "Go to log in" : "Back to log in"}
        </Link>
      </p>
    </AuthShell>
  );
}
