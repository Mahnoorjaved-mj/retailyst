import { apiResponse } from "./api";

/** Download a file from the API (with the access token) and save it under the given name. */
export async function downloadFile(path: string, fileName: string): Promise<void> {
  const res = await apiResponse(path);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
