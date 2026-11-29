import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ReleaseNotesDialog } from "./release-notes-dialog";

const releaseNotes = vi.fn();
vi.mock("@/features/releases/actions", () => ({
  releaseNotes: (...args: unknown[]) => releaseNotes(...args),
}));

vi.mock("@/features/ai", () => ({
  AiSuggestion: ({ params, onResult }: { params: Record<string, unknown>; onResult: (r: { result_id: string }) => void }) => (
    <button type="button" onClick={() => onResult({ result_id: "r1" })}>Generate notes for {String(params.tag)}</button>
  ),
}));

const BODY = "Login is faster.\n\n---\n<!-- conventional changelog -->\n\n## v2.0.0";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("ReleaseNotesDialog", () => {
  it("previews the release body with a dry run and writes it only on request", async () => {
    releaseNotes.mockResolvedValueOnce({ ok: true, data: { tag: "v2.0.0", url: "https://h/releases/v2.0.0", body: BODY, dry_run: true } });
    render(<ReleaseNotesDialog projectId="p" appId="a" tag="v2.0.0" onClose={() => undefined} />);

    const write = screen.getByRole("button", { name: "Write to the release" });
    expect(write).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Generate notes for v2.0.0" }));

    await waitFor(() => expect(releaseNotes).toHaveBeenCalledWith("p", "a", "v2.0.0", "r1", true));
    expect(await screen.findByText(/Login is faster\./)).toBeInTheDocument();
    expect(releaseNotes).toHaveBeenCalledTimes(1);

    releaseNotes.mockResolvedValueOnce({ ok: true, data: { tag: "v2.0.0", url: "https://h/releases/v2.0.0", body: BODY, dry_run: false } });
    fireEvent.click(write);

    await waitFor(() => expect(releaseNotes).toHaveBeenLastCalledWith("p", "a", "v2.0.0", "r1", false));
    expect(await screen.findByRole("status")).toHaveTextContent("Written to the release");
    expect(screen.getByRole("link", { name: "view it" })).toHaveAttribute("href", "https://h/releases/v2.0.0");
  });

  it("shows why the notes cannot be written", async () => {
    releaseNotes.mockResolvedValueOnce({ ok: false, error: "v2.0.0 has no release on the code host to write notes into" });
    render(<ReleaseNotesDialog projectId="p" appId="a" tag="v2.0.0" onClose={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: "Generate notes for v2.0.0" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("no release on the code host");
    expect(screen.getByRole("button", { name: "Write to the release" })).toBeDisabled();
  });
});
