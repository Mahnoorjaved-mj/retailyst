import type { ReactNode } from "react";
import { Link } from "react-router";

import { Alert, Button, Card, formatDateTime } from "@shared/index";

import { UploadStatusBadge } from "../../components/StatusBadges";
import type { Upload } from "../../types";
import { KIND_LABELS } from "./kinds";
import { useDownloadRejected } from "./useDownloadRejected";

function Stat({ label, value, tone }: { label: string; value: number; tone?: string }) {
  return (
    <Card>
      <p className="text-sm text-slate-500">{label}</p>
      <p className={`mt-1 text-2xl font-semibold ${tone ?? "text-slate-900"}`}>
        {value.toLocaleString()}
      </p>
    </Card>
  );
}

interface UploadReportProps {
  upload: Upload;
  /** Shown at the bottom, for example "Upload another file". */
  actions?: ReactNode;
}

/** The result of one upload: row counts, message, rejected rows and next steps. */
export function UploadReport({ upload, actions }: UploadReportProps) {
  const rejected = useDownloadRejected();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
        <UploadStatusBadge status={upload.status} />
        <span className="font-medium text-slate-900">{upload.file_name}</span>
        <span>
          {KIND_LABELS[upload.kind]}, uploaded {formatDateTime(upload.created_at)}
          {upload.uploaded_by ? ` by ${upload.uploaded_by}` : ""}
        </span>
      </div>

      {upload.status === "failed" && (
        <Alert tone="error">
          {upload.message ?? "This upload failed. Please check the file and try again."}
        </Alert>
      )}
      {upload.status !== "failed" && upload.message && <Alert tone="info">{upload.message}</Alert>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Rows in file" value={upload.rows_total} />
        <Stat label="Loaded" value={upload.rows_ok} tone="text-green-700" />
        <Stat
          label="Rejected"
          value={upload.rows_bad}
          tone={upload.rows_bad > 0 ? "text-red-700" : undefined}
        />
        <Stat label="Already loaded" value={upload.rows_skipped} />
      </div>

      {upload.rows_bad > 0 && (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-slate-600">
              Some rows could not be loaded. Download them with the reason, fix them in Excel and
              upload them again.
            </p>
            <Button
              variant="secondary"
              loading={rejected.busyId === upload.id}
              onClick={() => rejected.download(upload)}
            >
              Download rejected rows
            </Button>
          </div>
          {rejected.error && (
            <div className="mt-3">
              <Alert tone="error">{rejected.error}</Alert>
            </div>
          )}
        </Card>
      )}

      <div className="flex flex-wrap items-center gap-4 text-sm">
        <Link to="/data/readiness" className="font-medium text-brand-700 hover:underline">
          Check data readiness
        </Link>
        <Link to="/data/matches" className="font-medium text-brand-700 hover:underline">
          Review product matches
        </Link>
        {actions}
      </div>
    </div>
  );
}
