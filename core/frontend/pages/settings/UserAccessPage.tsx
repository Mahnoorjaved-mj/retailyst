import { Link, useParams } from "react-router";

import { ErrorState, LoadingState, PageHeader } from "@shared/index";

import { useBranches, useStoreUsersList, useUserAccess } from "../../api/store";
import { AccessForm } from "./AccessForm";

export default function UserAccessPage() {
  const { userId = "" } = useParams();
  const access = useUserAccess(userId);
  const branches = useBranches();
  const users = useStoreUsersList();
  const user = users.data?.find((u) => u.id === userId);

  const failed = access.isError ? access : branches.isError ? branches : null;

  return (
    <>
      <Link
        to="/settings/users"
        className="mb-2 inline-block text-sm text-brand-700 hover:underline"
      >
        &larr; All users
      </Link>
      <PageHeader
        title={user ? `Access for ${user.full_name}` : "User access"}
        description={user?.email}
      />
      {failed && <ErrorState message={failed.error?.message} onRetry={() => failed.refetch()} />}
      {!failed && (access.isPending || branches.isPending) && <LoadingState />}
      {access.isSuccess && branches.isSuccess && (
        <AccessForm key={userId} userId={userId} access={access.data} branches={branches.data} />
      )}
    </>
  );
}
