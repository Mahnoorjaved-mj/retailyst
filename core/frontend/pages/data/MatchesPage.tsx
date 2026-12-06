import { useState } from "react";

import {
  Alert,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Tabs,
  type TabItem,
} from "@shared/index";

import { useMatches } from "../../api/data";
import { useMe } from "../../auth/AuthProvider";
import type { MatchStatus } from "../../types";
import { MatchCard } from "./MatchCard";

const TABS: TabItem<MatchStatus>[] = [
  { key: "new", label: "New" },
  { key: "merged", label: "Merged" },
  { key: "rejected", label: "Rejected" },
];

const EMPTY: Record<MatchStatus, string> = {
  new: "No products to review. We add suggestions here after each upload.",
  merged: "You have not merged any products yet.",
  rejected: "You have not marked any pairs as different yet.",
};

export default function MatchesPage() {
  const me = useMe();
  const [status, setStatus] = useState<MatchStatus>("new");
  const matches = useMatches(status);

  return (
    <>
      <PageHeader
        title="Product matching"
        description="Products that look like the same item under two names or codes."
      />
      <div className="mb-4">
        <Alert tone="info">
          We never merge products by ourselves. You decide if two products are the same item.
        </Alert>
      </div>
      <Tabs label="Match status" tabs={TABS} value={status} onChange={setStatus} />

      {matches.isPending && <LoadingState />}
      {matches.isError && <ErrorState message={matches.error.message} onRetry={matches.refetch} />}
      {matches.isSuccess &&
        (matches.data.length === 0 ? (
          <EmptyState title="Nothing here" message={EMPTY[status]} />
        ) : (
          <div className="space-y-3">
            {matches.data.map((match) => (
              <MatchCard
                key={match.id}
                match={match}
                canDecide={status === "new" && me.permissions.can_upload}
              />
            ))}
          </div>
        ))}
    </>
  );
}
