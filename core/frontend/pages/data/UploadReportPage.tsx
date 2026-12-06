import type { ReactNode } from "react";
import { Link, useParams } from "react-router";

import { Alert, Button, ErrorState, LoadingState, PageHeader } from "@shared/index";

import { isFinished, useRetryUpload, useUpload } from "../../api/data";
import { useMe } from "../../auth/AuthProvider";
import { UploadProgress } from "./UploadProgress";
import { UploadReport } from "./UploadReport";

export default function UploadReportPage() {
  const { uploadId = "" } = useParams();
  const me = useMe();
  const upload = useUpload(uploadId);
  const retry = useRetryUpload();
  const canUpload = me.permissions.can_upload;

  let body: ReactNode;
  if (upload.isPending) body = <LoadingState />;
  else if (upload.isError)
    body = <ErrorState message={upload.error.message} onRetry={upload.refetch} />;
  else if (!isFinished(upload.data)) body = <UploadProgress upload={upload.data} />;
  else
    body = (
      <UploadReport
        upload={upload.data}
        actions={
          canUpload ? (
            <>
              {upload.data.can_retry && (
                <Button
                  variant="secondary"
                  loading={retry.isPending}
                  onClick={() => retry.mutate(upload.data.id)}
                >
                  Retry
                </Button>
              )}
              <Link to="/data/upload" className="font-medium text-brand-700 hover:underline">
                Upload another file
              </Link>
            </>
          ) : null
        }
      />
    );

  return (
    <>
      <Link to="/data/uploads" className="mb-2 inline-block text-sm text-brand-700 hover:underline">
        &larr; Upload history
      </Link>
      <PageHeader title="Upload report" />
      {retry.isError && (
        <div className="mb-4">
          <Alert tone="error">{retry.error.message}</Alert>
        </div>
      )}
      {body}
    </>
  );
}
