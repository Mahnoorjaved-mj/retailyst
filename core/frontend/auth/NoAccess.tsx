import { Link } from "react-router";

import { Card } from "@shared/index";

export function NoAccess({ reason }: { reason?: string }) {
  return (
    <Card title="You do not have access to this page">
      <p className="text-sm text-slate-600">
        {reason ?? "Ask your Store Admin if you think you should be able to open it."}{" "}
        <Link to="/" className="font-medium text-brand-700 hover:underline">
          Go to the home page
        </Link>
      </p>
    </Card>
  );
}
