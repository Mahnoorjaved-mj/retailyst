import { PageHeader } from "@shared/index";

import { AuditLogView } from "../../components/AuditLogView";

export default function AuditLogPage() {
  return (
    <>
      <PageHeader
        title="Audit log"
        description="Who did what, in every store. The newest entries come first."
      />
      <AuditLogView />
    </>
  );
}
