import { Link } from "react-router";

import { Card, EmptyState, PageHeader } from "@shared/index";

import { APPS } from "../apps";
import { useMe } from "../auth/AuthProvider";

export default function HomePage() {
  const me = useMe();

  if (me.role === "super_admin") {
    return (
      <>
        <PageHeader title={`Welcome, ${me.full_name}`} description="You look after all stores." />
        <Link to="/admin/stores" className="group block max-w-sm">
          <Card className="transition group-hover:border-brand-500">
            <h2 className="mb-1 font-semibold text-slate-900">Stores</h2>
            <p className="text-sm text-slate-600">
              Create stores, turn apps on or off and invite Store Admins.
            </p>
          </Card>
        </Link>
      </>
    );
  }

  const apps = APPS.filter((app) => me.apps.includes(app.key));
  return (
    <>
      <PageHeader
        title={`Welcome, ${me.full_name}`}
        description={apps.length ? "Choose an app to get started." : undefined}
      />
      {apps.length === 0 ? (
        <EmptyState
          title="No apps yet"
          message="No apps are turned on for you yet. Ask your Store Admin to give you access."
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {apps.map((app) => (
            <Link key={app.key} to={app.path} className="group">
              <Card className="h-full transition group-hover:border-brand-500">
                <h2 className="mb-1 font-semibold text-slate-900">{app.name}</h2>
                <p className="text-sm text-slate-600">{app.description}</p>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </>
  );
}
