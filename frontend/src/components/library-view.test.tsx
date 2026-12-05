import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, type MockInstance, vi } from "vitest";

import * as client from "@/lib/client";
import { LibraryProvider } from "@/lib/library";
import type { DocumentInfo } from "@/lib/types";

import { LibraryView } from "./library-view";

// Drawing a page needs a real browser; the thumbnail has no logic worth faking here.
vi.mock("./thumbnail", () => ({ Thumbnail: () => null }));

const DOCUMENT: DocumentInfo = {
  id: 7,
  filename: "report.pdf",
  page_count: 3,
  chunk_count: 1,
  created_at: "2026-12-05T10:00:00Z",
};

beforeEach(() => {
  vi.spyOn(client, "getConfig").mockResolvedValue(client.LOCAL_CONFIG);
});

function show() {
  render(
    <LibraryProvider>
      <LibraryView />
    </LibraryProvider>,
  );
}

const fileInput = () => document.querySelector<HTMLInputElement>('input[type="file"]')!;
const pdf = (name: string) => new File(["%PDF-"], name, { type: "application/pdf" });

describe("LibraryView", () => {
  let list: MockInstance<typeof client.listDocuments>;

  beforeEach(() => {
    list = vi.spyOn(client, "listDocuments").mockResolvedValue([DOCUMENT]);
  });

  it("lists documents with their pages and passages", async () => {
    show();

    expect(await screen.findByRole("heading", { name: "report.pdf" })).toBeInTheDocument();
    expect(screen.getByText("3 pages · 1 passage")).toBeInTheDocument();
  });

  it("says when the shelf is empty", async () => {
    list.mockResolvedValue([]);
    show();

    expect(await screen.findByText(/The shelf is empty/)).toBeInTheDocument();
  });

  it("explains a failure to load and can try again", async () => {
    list.mockRejectedValueOnce(new client.ApiError("Cannot reach the Cited server."));
    show();

    expect(await screen.findByRole("alert")).toHaveTextContent("Cannot reach");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByRole("heading", { name: "report.pdf" })).toBeInTheDocument();
  });

  it("uploads a chosen file and refreshes the shelf", async () => {
    list.mockResolvedValueOnce([]);
    const upload = vi.spyOn(client, "uploadDocument").mockResolvedValue(DOCUMENT);
    show();
    await screen.findByText(/The shelf is empty/);

    await userEvent.upload(fileInput(), pdf("report.pdf"));

    expect(await screen.findByRole("heading", { name: "report.pdf" })).toBeInTheDocument();
    expect(upload).toHaveBeenCalledOnce();
  });

  it("shows the server's reason when an upload is rejected", async () => {
    vi.spyOn(client, "uploadDocument").mockRejectedValue(
      new client.ApiError("The PDF has no selectable text."),
    );
    show();

    await userEvent.upload(fileInput(), pdf("scan.pdf"));

    expect(await screen.findByText("The PDF has no selectable text.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByText("scan.pdf")).not.toBeInTheDocument();
  });

  it("refreshes the shelf after a failed upload, in case the file arrived", async () => {
    list.mockResolvedValueOnce([]).mockResolvedValue([DOCUMENT]);
    vi.spyOn(client, "uploadDocument").mockRejectedValue(
      new client.ApiError("Cannot reach the Cited server."),
    );
    show();
    await screen.findByText(/The shelf is empty/);

    await userEvent.upload(fileInput(), pdf("report.pdf"));

    expect(await screen.findByText("Cannot reach the Cited server.")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "report.pdf" })).toBeInTheDocument();
  });

  it("refuses an oversized file without sending it", async () => {
    const upload = vi.spyOn(client, "uploadDocument");
    show();
    const big = pdf("big.pdf");
    Object.defineProperty(big, "size", { value: client.LOCAL_CONFIG.max_upload_mb * 1024 * 1024 + 1 });

    await userEvent.upload(fileInput(), big);

    expect(screen.getByText("PDF is larger than 25 MB.")).toBeInTheDocument();
    expect(upload).not.toHaveBeenCalled();
  });

  it("asks before deleting, naming the document", async () => {
    const remove = vi.spyOn(client, "deleteDocument").mockResolvedValue();
    show();
    await userEvent.click(await screen.findByRole("button", { name: "Delete report.pdf" }));

    await userEvent.click(screen.getByRole("button", { name: "Keep it" }));
    expect(remove).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole("button", { name: "Delete report.pdf" }));
    list.mockResolvedValue([]);
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));

    await waitFor(() => expect(remove).toHaveBeenCalledWith(7));
    expect(await screen.findByText(/The shelf is empty/)).toBeInTheDocument();
  });
});

describe("the public demo", () => {
  const demo = {
    demo: true,
    max_upload_mb: 10,
    max_pages: 30,
    max_documents: 3,
    upload_ttl_hours: 24,
  };

  it("states its limits, protects the library and dates what it will remove", async () => {
    vi.spyOn(client, "getConfig").mockResolvedValue(demo);
    vi.spyOn(client, "listDocuments").mockResolvedValue([
      { ...DOCUMENT, id: 1, filename: "library.pdf", protected: true },
      { ...DOCUMENT, id: 2, filename: "mine.pdf", expires_at: "2026-12-06T10:00:00Z" },
    ]);
    show();

    expect(await screen.findByText(/Up to 10 MB and 30 pages each/)).toBeInTheDocument();
    expect(screen.getByText(/You can keep 3 documents/)).toBeInTheDocument();
    expect(await screen.findByText("Demo library")).toBeInTheDocument();
    expect(screen.getByText(/^Removed 6 Dec/)).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /^Delete / })).toHaveLength(1);
  });

  it("turns a file away before sending it when it is over the demo size", async () => {
    vi.spyOn(client, "getConfig").mockResolvedValue(demo);
    vi.spyOn(client, "listDocuments").mockResolvedValue([]);
    const upload = vi.spyOn(client, "uploadDocument");
    show();
    await screen.findByText(/This is a public demo/);
    const big = new File([new Uint8Array(11 * 1024 * 1024)], "big.pdf", {
      type: "application/pdf",
    });

    await userEvent.upload(fileInput(), big);

    expect(screen.getByText("PDF is larger than 10 MB.")).toBeInTheDocument();
    expect(upload).not.toHaveBeenCalled();
  });
});
