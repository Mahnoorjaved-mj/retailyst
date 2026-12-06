import { useState } from "react";
import { Link } from "react-router";

import {
  Alert,
  Button,
  EmptyState,
  ErrorState,
  formatDateTime,
  LoadingState,
  Modal,
  PageHeader,
  Table,
} from "@shared/index";

import { useDeleteUpload, useRetryUpload, useUploads } from "../../api/data";
import { useMe } from "../../auth/AuthProvider";
import { UploadStatusBadge } from "../../components/StatusBadges";
import type { Upload } from "../../types";
import { KIND_LABELS } from "./kinds";
import { useDownloadRejected } from "./useDownloadRejected";

export default function UploadHistoryPage() {
  const me = useMe();
  const canUpload = me.permissions.can_upload;
  const uploads = useUploads();
  const rejected = useDownloadRejected();
  const retry = useRetryUpload();
  const [deleting, setDeleting] = useState<Upload | null>(null);

  const uploadLink = canUpload ? (
    <Link
      to="/data/upload"
      className="rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
    >
      Upload data
    </Link>
  ) : null;

  return (
    <>
      <PageHeader
        title="Upload history"
        description="Every file sent for your store, newest first."
        actions={uploadLink}
      />
      {rejected.error && (
        <div className="mb-4">
          <Alert tone="error">{rejected.error}</Alert>
        </div>
      )}
      {retry.isError && (
        <div className="mb-4">
          <Alert tone="error">{retry.error.message}</Alert>
        </div>
      )}

      {uploads.isPending && <LoadingState />}
      {uploads.isError && <ErrorState message={uploads.error.message} onRetry={uploads.refetch} />}
      {uploads.isSuccess &&
        (uploads.data.length === 0 ? (
          <EmptyState
            title="No uploads yet"
            message={
              canUpload
                ? "Upload your first file to get started."
                : "Nobody has uploaded a file yet."
            }
            action={uploadLink}
          />
        ) : (
          <Table
            caption="Upload history"
            headers={[
              "File",
              "Kind",
              "Status",
              "Loaded / rejected / already loaded",
              "Uploaded by",
              "Date",
              "",
            ]}
          >
            {uploads.data.map((upload) => (
              <tr key={upload.id}>
                <td className="font-medium break-all text-slate-900">{upload.file_name}</td>
                <td>{KIND_LABELS[upload.kind]}</td>
                <td>
                  <UploadStatusBadge status={upload.status} />
                </td>
                <td className="whitespace-nowrap">
                  <span className="text-green-700">{upload.rows_ok.toLocaleString()}</span>
                  {" / "}
                  <span className={upload.rows_bad > 0 ? "text-red-700" : undefined}>
                    {upload.rows_bad.toLocaleString()}
                  </span>
                  {" / "}
                  {upload.rows_skipped.toLocaleString()}
                </td>
                <td>{upload.uploaded_by ?? "-"}</td>
                <td className="whitespace-nowrap">{formatDateTime(upload.created_at)}</td>
                <td>
                  <div className="flex flex-wrap justify-end gap-1">
                    <Link
                      to={`/data/uploads/${upload.id}`}
                      className="rounded-md px-3 py-2 text-sm font-medium text-brand-700 hover:bg-brand-50"
                    >
                      View report
                    </Link>
                    {upload.rows_bad > 0 && (
                      <Button
                        variant="ghost"
                        loading={rejected.busyId === upload.id}
                        onClick={() => rejected.download(upload)}
                      >
                        Download rejected rows
                      </Button>
                    )}
                    {canUpload && upload.can_retry && (
                      <Button
                        variant="ghost"
                        loading={retry.isPending && retry.variables === upload.id}
                        onClick={() => retry.mutate(upload.id)}
                      >
                        Retry
                      </Button>
                    )}
                    {canUpload && (
                      <Button variant="ghost" onClick={() => setDeleting(upload)}>
                        Delete
                      </Button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </Table>
        ))}

      <DeleteUploadModal upload={deleting} onClose={() => setDeleting(null)} />
    </>
  );
}

function DeleteUploadModal({ upload, onClose }: { upload: Upload | null; onClose: () => void }) {
  const remove = useDeleteUpload();

  function close() {
    remove.reset();
    onClose();
  }

  return (
    <Modal
      open={upload !== null}
      onClose={close}
      title="Delete this upload?"
      footer={
        <>
          <Button variant="secondary" onClick={close}>
            Cancel
          </Button>
          <Button
            variant="danger"
            loading={remove.isPending}
            onClick={() => upload && remove.mutate(upload.id, { onSuccess: close })}
          >
            Delete upload
          </Button>
        </>
      }
    >
      <div className="space-y-3 text-sm text-slate-700">
        {remove.isError && <Alert tone="error">{remove.error.message}</Alert>}
        <p>
          This removes <span className="font-medium">{upload?.file_name}</span> and all rows that
          came from this file. Reports will no longer include them. This cannot be undone.
        </p>
      </div>
    </Modal>
  );
}
