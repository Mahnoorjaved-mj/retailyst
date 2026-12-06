import { Card, PageHeader } from "@shared/index";

export default function AdminPage() {
  return (
    <>
      <PageHeader title="Admin" description="Stores, branches, users and access." />
      <Card title="Coming in Phase 2">
        <p className="text-sm text-slate-600">
          Store setup, branches, users, app switches and the Data Hub are built in Phase 2 (14 - 27
          Dec 2026).
        </p>
      </Card>
    </>
  );
}
