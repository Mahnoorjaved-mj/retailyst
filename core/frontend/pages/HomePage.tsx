import { Link } from "react-router";

import { Card, PageHeader } from "@shared/index";

import { APPS } from "../apps";
import { useAuth } from "../auth/AuthProvider";

export default function HomePage() {
  const { user } = useAuth();

  return (
    <>
      <PageHeader
        title={`Welcome, ${user?.full_name ?? ""}`}
        description="Choose an app to get started."
      />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {APPS.map((app) => (
          <Link key={app.key} to={app.path} className="group">
            <Card className="h-full transition group-hover:border-brand-500">
              <h2 className="mb-1 font-semibold text-slate-900">{app.name}</h2>
              <p className="text-sm text-slate-600">{app.description}</p>
            </Card>
          </Link>
        ))}
      </div>
    </>
  );
}
