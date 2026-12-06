import { useState } from "react";

import {
  Alert,
  Button,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Table,
} from "@shared/index";

import { useBranches } from "../../api/store";
import type { Branch } from "../../types";
import { BranchModal } from "./BranchModal";

export default function BranchesPage() {
  const branches = useBranches();
  // null = closed, "new" = add, a branch = edit
  const [editing, setEditing] = useState<Branch | "new" | null>(null);

  return (
    <>
      <PageHeader
        title="Branches"
        description="The shops or locations of your store."
        actions={<Button onClick={() => setEditing("new")}>Add branch</Button>}
      />
      <div className="mb-4">
        <Alert tone="info">The branch code must match the code in your POS files.</Alert>
      </div>

      {branches.isPending && <LoadingState />}
      {branches.isError && (
        <ErrorState message={branches.error.message} onRetry={branches.refetch} />
      )}
      {branches.isSuccess &&
        (branches.data.length === 0 ? (
          <EmptyState
            title="No branches yet"
            message="Add your first branch so we can read your sales files."
            action={<Button onClick={() => setEditing("new")}>Add branch</Button>}
          />
        ) : (
          <Table caption="Branches" headers={["Code", "Name", ""]}>
            {branches.data.map((branch) => (
              <tr key={branch.id}>
                <td className="font-mono">{branch.code}</td>
                <td>{branch.name}</td>
                <td className="text-right">
                  <Button variant="ghost" onClick={() => setEditing(branch)}>
                    Edit
                  </Button>
                </td>
              </tr>
            ))}
          </Table>
        ))}

      <BranchModal
        branch={editing === "new" ? null : editing}
        open={editing !== null}
        onClose={() => setEditing(null)}
      />
    </>
  );
}
