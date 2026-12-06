import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { mockFetch } from "@shared/test/mockFetch";

import { logIn, renderAt, STORE_ADMIN } from "../../test/renderApp";
import type { Upload } from "../../types";

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

const FAILED: Upload = {
  id: "upload-1",
  kind: "sales",
  file_name: "sales.csv",
  status: "failed",
  rows_total: 0,
  rows_ok: 0,
  rows_bad: 0,
  rows_skipped: 0,
  message: "The server restarted while this file was processing. Click Retry.",
  uploaded_by: "sara@example.com",
  created_at: "2026-12-07T10:00:00Z",
  finished_at: "2026-12-07T10:01:00Z",
  can_retry: true,
};

describe("UploadHistoryPage", () => {
  it("retries a failed upload whose file is kept", async () => {
    logIn();
    const fetchSpy = mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/data/uploads": [FAILED, { ...FAILED, id: "upload-2", can_retry: false }],
      "POST /api/v1/data/uploads/upload-1/retry": { ...FAILED, status: "pending" },
    });

    renderAt("/data/uploads");

    const buttons = await screen.findAllByRole("button", { name: "Retry" });
    expect(buttons).toHaveLength(1);
    fireEvent.click(buttons[0]);

    await waitFor(() =>
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.stringContaining("/api/v1/data/uploads/upload-1/retry"),
        expect.objectContaining({ method: "POST" }),
      ),
    );
  });
});
