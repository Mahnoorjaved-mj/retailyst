import { screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { mockFetch } from "@shared/test/mockFetch";

import { logIn, renderAt, STORE_ADMIN } from "../../test/renderApp";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("UploadPage", () => {
  it("shows step 1 with the three kinds and the file input to a Store Admin", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/data/limits": { max_file_mb: 20, max_rows: 500000 },
    });

    renderAt("/data/upload");

    expect(await screen.findByRole("heading", { name: "Upload data" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /Sales/ })).toBeChecked();
    expect(screen.getByRole("radio", { name: /Products/ })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /Stock/ })).toBeInTheDocument();
    expect(screen.getByLabelText("File")).toHaveAttribute("type", "file");
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
    expect(await screen.findByText(/up to 20 MB/)).toBeInTheDocument();
    expect(screen.getByRole("listitem", { current: "step" })).toHaveTextContent("Choose file");
  });

  it("sends logged-out users to the login page", async () => {
    const fetchSpy = mockFetch({});

    const router = renderAt("/data/upload");

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe("/login");
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("shows a no-access card to users who cannot upload", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": {
        ...STORE_ADMIN,
        role: "staff",
        permissions: { can_upload: false, can_use_whatsapp: false, can_approve: false },
      },
    });

    renderAt("/data/upload");

    expect(
      await screen.findByRole("heading", { name: "You do not have access to this page" }),
    ).toBeInTheDocument();
  });
});
