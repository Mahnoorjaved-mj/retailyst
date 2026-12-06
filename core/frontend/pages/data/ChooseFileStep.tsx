import { useId, useState, type FormEvent } from "react";

import { Alert, Button, Card, downloadFile, errorText } from "@shared/index";

import { templatePath, useLimits, usePreview } from "../../api/data";
import type { DataKind, UploadPreview } from "../../types";
import { ACCEPTED_EXTENSIONS, KINDS } from "./kinds";

interface ChooseFileStepProps {
  kind: DataKind;
  file: File | null;
  onKindChange: (kind: DataKind) => void;
  onFileChange: (file: File | null) => void;
  onPreview: (preview: UploadPreview) => void;
}

/** Step 1: what kind of data, which file, then read a preview from the server. */
export function ChooseFileStep({
  kind,
  file,
  onKindChange,
  onFileChange,
  onPreview,
}: ChooseFileStepProps) {
  const fileId = useId();
  const limits = useLimits();
  const preview = usePreview();
  const [fileError, setFileError] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  function checkFile(chosen: File | null): string | null {
    if (!chosen) return null;
    const name = chosen.name.toLowerCase();
    if (!ACCEPTED_EXTENSIONS.some((ext) => name.endsWith(ext))) {
      return "Please choose a .csv or .xlsx file.";
    }
    if (chosen.size === 0) return "This file is empty.";
    const maxMb = limits.data?.max_file_mb;
    if (maxMb && chosen.size > maxMb * 1024 * 1024) {
      return `This file is too big. The limit is ${maxMb} MB.`;
    }
    return null;
  }

  function handleFile(chosen: File | null) {
    preview.reset();
    setFileError(checkFile(chosen));
    onFileChange(chosen);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const problem = checkFile(file);
    setFileError(problem);
    if (!file || problem) return;
    preview.mutate({ kind, file }, { onSuccess: onPreview });
  }

  async function downloadTemplate(templateKind: DataKind) {
    setDownloadError(null);
    try {
      await downloadFile(templatePath(templateKind), `retailyst-${templateKind}-template.csv`);
    } catch (err) {
      setDownloadError(errorText(err, "Could not download the template."));
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <Card>
        <fieldset>
          <legend className="mb-3 text-base font-semibold text-slate-900">
            What is in your file?
          </legend>
          <div className="grid gap-3 md:grid-cols-3">
            {KINDS.map((option) => (
              <label
                key={option.value}
                className={`flex cursor-pointer gap-3 rounded-lg border p-4 transition has-focus-visible:ring-2 has-focus-visible:ring-brand-500/40 ${
                  kind === option.value
                    ? "border-brand-500 bg-brand-50"
                    : "border-slate-200 hover:border-slate-300"
                }`}
              >
                <input
                  type="radio"
                  name="kind"
                  value={option.value}
                  checked={kind === option.value}
                  onChange={() => {
                    preview.reset();
                    onKindChange(option.value);
                  }}
                  className="mt-1 accent-brand-600"
                />
                <span>
                  <span className="block font-medium text-slate-900">{option.label}</span>
                  <span className="block text-sm text-slate-600">{option.help}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>
      </Card>

      <Card title="Your file">
        <div className="space-y-3">
          <div>
            <label htmlFor={fileId} className="mb-1 block text-sm font-medium text-slate-700">
              File
            </label>
            <input
              id={fileId}
              type="file"
              accept={ACCEPTED_EXTENSIONS.join(",")}
              aria-describedby={`${fileId}-help`}
              onChange={(e) => handleFile(e.target.files?.[0] ?? null)}
              className="block w-full text-sm text-slate-700 file:mr-3 file:rounded-md file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:text-sm file:font-medium file:text-brand-700 hover:file:bg-brand-100"
            />
            <p id={`${fileId}-help`} className="mt-1 text-xs text-slate-500">
              A .csv or .xlsx file
              {limits.data
                ? `, up to ${limits.data.max_file_mb} MB and ${limits.data.max_rows.toLocaleString()} rows.`
                : "."}
            </p>
          </div>
          {file && (
            <p className="text-sm text-slate-700">
              Chosen file: <span className="font-medium">{file.name}</span>
            </p>
          )}
          {fileError && <Alert tone="error">{fileError}</Alert>}
          {preview.isError && <Alert tone="error">{preview.error.message}</Alert>}
          <p className="text-sm text-slate-600">
            Not sure how your file should look? Download a template:{" "}
            {KINDS.map((option, index) => (
              <span key={option.value}>
                {index > 0 && ", "}
                <button
                  type="button"
                  onClick={() => downloadTemplate(option.value)}
                  className="font-medium text-brand-700 hover:underline"
                >
                  {option.label}
                </button>
              </span>
            ))}
            .
          </p>
          {downloadError && <Alert tone="error">{downloadError}</Alert>}
        </div>
      </Card>

      <div className="flex justify-end">
        <Button type="submit" loading={preview.isPending} disabled={!file || !!fileError}>
          Next
        </Button>
      </div>
    </form>
  );
}
