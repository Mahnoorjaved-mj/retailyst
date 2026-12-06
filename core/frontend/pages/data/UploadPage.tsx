import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { Alert, Button, PageHeader } from "@shared/index";

import { dataKeys, isFinished, useUpload } from "../../api/data";
import type { DataKind, UploadPreview } from "../../types";
import { ChooseFileStep } from "./ChooseFileStep";
import { MappingStep } from "./MappingStep";
import { StepIndicator } from "./StepIndicator";
import { UploadProgress } from "./UploadProgress";
import { UploadReport } from "./UploadReport";

/** The upload wizard: choose file -> match columns -> processing -> report. */
export default function UploadPage() {
  const queryClient = useQueryClient();
  const [kind, setKind] = useState<DataKind>("sales");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<UploadPreview | null>(null);
  const [uploadId, setUploadId] = useState<string | null>(null);
  const upload = useUpload(uploadId);
  const finished = isFinished(upload.data);

  let step = 1;
  if (uploadId) step = finished ? 4 : 3;
  else if (preview) step = 2;

  // New rows change readiness, matches and the history.
  useEffect(() => {
    if (finished) void queryClient.invalidateQueries({ queryKey: dataKeys.all });
  }, [finished, queryClient]);

  function startAgain() {
    setFile(null);
    setPreview(null);
    setUploadId(null);
  }

  return (
    <>
      <PageHeader
        title="Upload data"
        description="Send us your sales, products or stock as a CSV or Excel file."
      />
      <StepIndicator current={step} />

      {step === 1 && (
        <ChooseFileStep
          kind={kind}
          file={file}
          onKindChange={setKind}
          onFileChange={setFile}
          onPreview={setPreview}
        />
      )}
      {step === 2 && preview && file && (
        <MappingStep
          preview={preview}
          file={file}
          onBack={() => setPreview(null)}
          onStarted={(started) => setUploadId(started.id)}
        />
      )}
      {step === 3 &&
        (upload.isError ? (
          <Alert tone="error">Could not check the upload: {upload.error.message}</Alert>
        ) : (
          <UploadProgress upload={upload.data} />
        ))}
      {step === 4 && upload.data && (
        <UploadReport
          upload={upload.data}
          actions={<Button onClick={startAgain}>Upload another file</Button>}
        />
      )}
    </>
  );
}
