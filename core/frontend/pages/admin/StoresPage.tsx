import { useState } from "react";
import { Link } from "react-router";

import {
  Button,
  EmptyState,
  ErrorState,
  formatDate,
  Input,
  LoadingState,
  PageHeader,
  Select,
  Table,
} from "@shared/index";

import { useStores } from "../../api/admin";
import { StoreStatusBadge } from "../../components/StatusBadges";
import type { StoreStatus } from "../../types";
import { CreateStoreModal } from "./CreateStoreModal";

export default function StoresPage() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<StoreStatus | "">("");
  const [creating, setCreating] = useState(false);
  const stores = useStores({ search: search.trim(), status });
  const filtered = search.trim() !== "" || status !== "";

  return (
    <>
      <PageHeader
        title="Stores"
        description="Every store that uses Retailyst."
        actions={<Button onClick={() => setCreating(true)}>Create store</Button>}
      />
      <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_12rem]">
        <Input
          label="Search"
          type="search"
          placeholder="Store name"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <Select
          label="Status"
          value={status}
          onChange={(e) => setStatus(e.target.value as StoreStatus | "")}
          options={[
            { value: "", label: "All" },
            { value: "active", label: "Active" },
            { value: "suspended", label: "Suspended" },
          ]}
        />
      </div>

      {stores.isPending && <LoadingState />}
      {stores.isError && (
        <ErrorState message={stores.error.message} onRetry={() => stores.refetch()} />
      )}
      {stores.isSuccess &&
        (stores.data.length === 0 && !filtered ? (
          <EmptyState
            title="No stores yet"
            message="Create the first store to get started."
            action={<Button onClick={() => setCreating(true)}>Create store</Button>}
          />
        ) : (
          <Table
            caption="Stores"
            headers={["Name", "Country", "Currency", "Status", "Created"]}
            isEmpty={stores.data.length === 0}
            emptyMessage="No stores match your search."
          >
            {stores.data.map((store) => (
              <tr key={store.id}>
                <td>
                  <Link
                    to={`/admin/stores/${store.id}`}
                    className="font-medium text-brand-700 hover:underline"
                  >
                    {store.name}
                  </Link>
                </td>
                <td>{store.country}</td>
                <td>{store.currency}</td>
                <td>
                  <StoreStatusBadge status={store.status} />
                </td>
                <td className="whitespace-nowrap">{formatDate(store.created_at)}</td>
              </tr>
            ))}
          </Table>
        ))}

      <CreateStoreModal open={creating} onClose={() => setCreating(false)} />
    </>
  );
}
