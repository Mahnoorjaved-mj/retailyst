import { useState } from "react";

import { downloadFile, errorText } from "@shared/index";

import { errorsCsvPath } from "../../api/data";
import type { Upload } from "../../types";

/** Download the rejected rows of an upload as a CSV file. */
export function useDownloadRejected() {
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  async function download(upload: Upload) {
    setError(null);
    setBusyId(upload.id);
    try {
      const base = upload.file_name.replace(/\.[^.]+$/, "");
      await downloadFile(errorsCsvPath(upload.id), `${base}-rejected-rows.csv`);
    } catch (err) {
      setError(errorText(err, "Could not download the rejected rows."));
    } finally {
      setBusyId(null);
    }
  }

  return { download, error, busyId };
}
