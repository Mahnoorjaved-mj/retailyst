import { useState } from "react";

import { Alert, Button, Card, Select, Table } from "@shared/index";

import { useStartUpload } from "../../api/data";
import type { ColumnMapping, Upload, UploadPreview } from "../../types";
import { cleanMapping, initialMapping, KIND_LABELS, mappingErrors } from "./kinds";

interface MappingStepProps {
  preview: UploadPreview;
  file: File;
  onBack: () => void;
  onStarted: (upload: Upload) => void;
}

const NOT_IN_FILE = "— Not in my file —";

/** Step 2: say which column of the file holds each field, then start the upload. */
export function MappingStep({ preview, file, onBack, onStarted }: MappingStepProps) {
  const [{ mapping: startMapping, usedSaved }] = useState(() => initialMapping(preview));
  const [mapping, setMapping] = useState<ColumnMapping>(startMapping);
  const [showErrors, setShowErrors] = useState(false);
  const start = useStartUpload();

  const errors = mappingErrors(preview, mapping);
  const columnOptions = [
    { value: "", label: NOT_IN_FILE },
    ...preview.columns.map((column) => ({ value: column, label: column })),
  ];
  const sampleRows = preview.sample_rows.slice(0, 5);

  function handleStart() {
    setShowErrors(true);
    if (errors.length > 0) return;
    start.mutate(
      { kind: preview.kind, file, mapping: cleanMapping(mapping) },
      { onSuccess: onStarted },
    );
  }

  return (
    <div className="space-y-4">
      <Card title={`Match the columns of ${preview.file_name}`}>
        <div className="space-y-4">
          <p className="text-sm text-slate-600">
            For each {KIND_LABELS[preview.kind].toLowerCase()} field, choose the column in your file
            that holds it. We remember your choice for next time.
          </p>
          {usedSaved && (
            <Alert tone="info">We filled this in from the mapping you saved last time.</Alert>
          )}
          {preview.problems.length > 0 && !showErrors && (
            <Alert tone="warning">
              <ul className="list-inside list-disc">
                {preview.problems.map((problem) => (
                  <li key={problem}>{problem}</li>
                ))}
              </ul>
            </Alert>
          )}
          <div className="divide-y divide-slate-100">
            {preview.fields.map((field) => (
              <div
                key={field.name}
                className="grid items-center gap-2 py-2 sm:grid-cols-[1fr_minmax(0,18rem)]"
              >
                <div className="text-sm font-medium text-slate-800">
                  {field.label}
                  {field.required && (
                    <span className="ml-2 text-xs font-normal text-red-600">required</span>
                  )}
                  {preview.one_of.includes(field.name) && (
                    <span className="ml-2 text-xs font-normal text-slate-500">
                      (this or{" "}
                      {preview.one_of
                        .filter((n) => n !== field.name)
                        .map((n) => preview.fields.find((f) => f.name === n)?.label ?? n)
                        .join(", ")}
                      )
                    </span>
                  )}
                </div>
                <Select
                  label={`Column for ${field.label}`}
                  hideLabel
                  options={columnOptions}
                  value={mapping[field.name] ?? ""}
                  onChange={(e) => setMapping({ ...mapping, [field.name]: e.target.value })}
                />
              </div>
            ))}
          </div>
          {showErrors && errors.length > 0 && (
            <Alert tone="error">
              <ul className="list-inside list-disc">
                {errors.map((error) => (
                  <li key={error}>{error}</li>
                ))}
              </ul>
            </Alert>
          )}
          {start.isError && <Alert tone="error">{start.error.message}</Alert>}
        </div>
      </Card>

      <Card title="First rows of your file">
        <Table
          caption="First rows of your file"
          headers={preview.columns}
          isEmpty={sampleRows.length === 0}
          emptyMessage="The file has no rows under the header."
        >
          {sampleRows.map((row, index) => (
            <tr key={index}>
              {preview.columns.map((column) => (
                <td key={column} className="whitespace-nowrap">
                  {row[column]}
                </td>
              ))}
            </tr>
          ))}
        </Table>
      </Card>

      <div className="flex justify-between gap-2">
        <Button variant="secondary" onClick={onBack} disabled={start.isPending}>
          Back
        </Button>
        <Button onClick={handleStart} loading={start.isPending}>
          Start upload
        </Button>
      </div>
    </div>
  );
}
