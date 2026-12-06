import { Card, Spinner } from "@shared/index";

import type { Upload } from "../../types";

/** Step 3: the file is being read. The page checks again every 1.5 seconds. */
export function UploadProgress({ upload }: { upload: Upload | undefined }) {
  const text =
    upload?.status === "processing"
      ? "Reading and checking your rows. Large files can take a minute."
      : "Your file is in the queue. It starts in a moment.";
  return (
    <Card>
      <div className="flex flex-col items-center gap-3 py-8 text-center">
        <span className="text-brand-600">
          <Spinner size="lg" label="Processing" />
        </span>
        <p className="font-medium text-slate-900">
          {upload ? `Processing ${upload.file_name}...` : "Processing..."}
        </p>
        <p className="text-sm text-slate-600" aria-live="polite">
          {text}
        </p>
        <p className="text-xs text-slate-500">
          You can leave this page. The upload keeps going and you can find it in Upload history.
        </p>
      </div>
    </Card>
  );
}
