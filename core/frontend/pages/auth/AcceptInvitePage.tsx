import { Link, useNavigate, useSearchParams } from "react-router";

import { Alert, api } from "@shared/index";

import { useAuth } from "../../auth/AuthProvider";
import type { LoginResponse } from "../../types";
import { AuthShell } from "./AuthShell";
import { SetPasswordForm } from "./SetPasswordForm";

export default function AcceptInvitePage() {
  const [params] = useSearchParams();
  const token = params.get("token");
  const { loginWithTokens } = useAuth();
  const navigate = useNavigate();

  async function accept(password: string) {
    const result = await api<LoginResponse>("/api/v1/auth/accept-invite", {
      method: "POST",
      json: { token, password },
      auth: false,
    });
    await loginWithTokens(result);
    navigate("/", { replace: true });
  }

  return (
    <AuthShell title="Welcome to Retailyst">
      {token ? (
        <>
          <p className="text-sm text-slate-600">
            Choose a password to finish setting up your account.
          </p>
          <SetPasswordForm submitLabel="Set password and log in" onSubmit={accept} />
        </>
      ) : (
        <Alert tone="error">
          This link is missing its code. Please open the link from your invite email again.
        </Alert>
      )}
      <p className="text-center text-sm">
        <Link to="/login" className="font-medium text-brand-700 hover:underline">
          Back to log in
        </Link>
      </p>
    </AuthShell>
  );
}
