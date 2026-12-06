import { useState } from "react";
import { Link, useParams } from "react-router";

import { ErrorState, LoadingState, PageHeader, Tabs, type TabItem } from "@shared/index";

import { useStore } from "../../api/admin";
import { AuditLogView } from "../../components/AuditLogView";
import { StoreStatusBadge } from "../../components/StatusBadges";
import { StoreAdminTab } from "./StoreAdminTab";
import { StoreAppsTab } from "./StoreAppsTab";
import { StoreSettingsTab } from "./StoreSettingsTab";

type TabKey = "settings" | "apps" | "admin" | "audit";

const TABS: TabItem<TabKey>[] = [
  { key: "settings", label: "Settings" },
  { key: "apps", label: "Apps and features" },
  { key: "admin", label: "Store Admin" },
  { key: "audit", label: "Audit log" },
];

export default function StoreDetailPage() {
  const { storeId = "" } = useParams();
  const store = useStore(storeId);
  const [tab, setTab] = useState<TabKey>("settings");

  if (store.isPending) return <LoadingState />;
  if (store.isError) return <ErrorState message={store.error.message} onRetry={store.refetch} />;

  const s = store.data;
  return (
    <>
      <Link to="/admin/stores" className="mb-2 inline-block text-sm text-brand-700 hover:underline">
        &larr; All stores
      </Link>
      <PageHeader
        title={s.name}
        description={`${s.branch_count} branch${s.branch_count === 1 ? "" : "es"}, ${s.user_count} user${s.user_count === 1 ? "" : "s"}`}
        actions={<StoreStatusBadge status={s.status} />}
      />
      <Tabs label="Store sections" tabs={TABS} value={tab} onChange={setTab} />
      {tab === "settings" && <StoreSettingsTab store={s} />}
      {tab === "apps" && <StoreAppsTab storeId={s.id} />}
      {tab === "admin" && <StoreAdminTab storeId={s.id} />}
      {tab === "audit" && <AuditLogView storeId={s.id} />}
    </>
  );
}
