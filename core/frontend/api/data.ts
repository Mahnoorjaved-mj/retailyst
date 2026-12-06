import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, queryString } from "@shared/index";

import type {
  ColumnMapping,
  DataKind,
  DataLimits,
  MatchStatus,
  ProductMatch,
  Readiness,
  Upload,
  UploadPreview,
} from "../types";

const BASE = "/api/v1/data";

export const dataKeys = {
  all: ["data"] as const,
  uploads: ["data", "uploads"] as const,
  upload: (id: string) => ["data", "uploads", id] as const,
  readiness: ["data", "readiness"] as const,
  limits: ["data", "limits"] as const,
  matches: (status: MatchStatus) => ["data", "matches", status] as const,
};

export function isFinished(upload: Upload | undefined): boolean {
  return upload?.status === "done" || upload?.status === "failed";
}

export function errorsCsvPath(uploadId: string): string {
  return `${BASE}/uploads/${uploadId}/errors.csv`;
}

export function templatePath(kind: DataKind): string {
  return `${BASE}/templates/${kind}.csv`;
}

export function useLimits() {
  return useQuery({
    queryKey: dataKeys.limits,
    queryFn: () => api<DataLimits>(`${BASE}/limits`),
    staleTime: Infinity,
  });
}

export function usePreview() {
  return useMutation({
    mutationFn: ({ kind, file }: { kind: DataKind; file: File }) => {
      const form = new FormData();
      form.append("kind", kind);
      form.append("file", file);
      return api<UploadPreview>(`${BASE}/uploads/preview`, { method: "POST", body: form });
    },
  });
}

/** Save the column mapping for next time, then send the file. */
export function useStartUpload() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      kind,
      file,
      mapping,
    }: {
      kind: DataKind;
      file: File;
      mapping: ColumnMapping;
    }) => {
      await api(`${BASE}/mappings/${kind}`, { method: "PUT", json: { mapping } });
      const form = new FormData();
      form.append("kind", kind);
      form.append("file", file);
      form.append("mapping", JSON.stringify(mapping));
      return api<Upload>(`${BASE}/uploads`, { method: "POST", body: form });
    },
    onSuccess: (upload) => {
      queryClient.setQueryData(dataKeys.upload(upload.id), upload);
      return queryClient.invalidateQueries({ queryKey: dataKeys.uploads, exact: true });
    },
  });
}

/** One upload. While it is still running, it is checked again every 1.5 seconds. */
export function useUpload(id: string | null) {
  return useQuery({
    queryKey: dataKeys.upload(id ?? ""),
    queryFn: () => api<Upload>(`${BASE}/uploads/${id}`),
    enabled: id !== null,
    refetchInterval: (query) => (isFinished(query.state.data) ? false : 1500),
  });
}

export function useUploads(kind?: DataKind) {
  return useQuery({
    queryKey: [...dataKeys.uploads, "list", kind ?? "all"],
    queryFn: () => api<Upload[]>(`${BASE}/uploads${queryString({ kind, limit: 100 })}`),
    // While an upload is still running (for example after Retry), check again every 3 s.
    refetchInterval: (query) =>
      query.state.data?.some((upload) => !isFinished(upload)) ? 3000 : false,
  });
}

/** Process a failed upload again from its kept file. */
export function useRetryUpload() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<Upload>(`${BASE}/uploads/${id}/retry`, { method: "POST" }),
    onSuccess: (upload) => {
      queryClient.setQueryData(dataKeys.upload(upload.id), upload);
      return queryClient.invalidateQueries({ queryKey: dataKeys.uploads });
    },
  });
}

export function useDeleteUpload() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`${BASE}/uploads/${id}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: dataKeys.all }),
  });
}

export function useReadiness() {
  return useQuery({
    queryKey: dataKeys.readiness,
    queryFn: () => api<Readiness[]>(`${BASE}/readiness`),
  });
}

export function useMatches(status: MatchStatus) {
  return useQuery({
    queryKey: dataKeys.matches(status),
    queryFn: () => api<ProductMatch[]>(`${BASE}/product-matches${queryString({ status })}`),
  });
}

export function useDecideMatch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "a" | "b" | "reject" }) =>
      decision === "reject"
        ? api<ProductMatch>(`${BASE}/product-matches/${id}/reject`, { method: "POST" })
        : api<ProductMatch>(`${BASE}/product-matches/${id}/merge`, {
            method: "POST",
            json: { keep: decision },
          }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["data", "matches"] }),
  });
}
