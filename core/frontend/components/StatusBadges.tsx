import { Badge, type BadgeTone } from "@shared/index";

import type { StoreStatus, UploadStatus, UserStatus } from "../types";

const STORE: Record<StoreStatus, [BadgeTone, string]> = {
  active: ["green", "Active"],
  suspended: ["red", "Suspended"],
};

const USER: Record<UserStatus, [BadgeTone, string]> = {
  active: ["green", "Active"],
  invited: ["blue", "Invited"],
  inactive: ["gray", "Inactive"],
};

const UPLOAD: Record<UploadStatus, [BadgeTone, string]> = {
  pending: ["gray", "Waiting"],
  processing: ["blue", "Processing"],
  done: ["green", "Done"],
  failed: ["red", "Failed"],
};

export function StoreStatusBadge({ status }: { status: StoreStatus }) {
  const [tone, label] = STORE[status] ?? ["gray", status];
  return <Badge tone={tone}>{label}</Badge>;
}

export function UserStatusBadge({ status }: { status: UserStatus }) {
  const [tone, label] = USER[status] ?? ["gray", status];
  return <Badge tone={tone}>{label}</Badge>;
}

export function UploadStatusBadge({ status }: { status: UploadStatus }) {
  const [tone, label] = UPLOAD[status] ?? ["gray", status];
  return <Badge tone={tone}>{label}</Badge>;
}
