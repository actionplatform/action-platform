import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { APPS, finding, report } from "./fixtures";
import { SecurityView } from "./security-view";

const mocks = vi.hoisted(() => ({ fixPrompt: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p1/security",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("./actions", () => ({
  scanProject: vi.fn(async () => ({ ok: true, data: null })),
  acceptRisk: vi.fn(async () => ({ ok: true, data: null })),
  fixPrompt: mocks.fixPrompt,
}));

const MARKDOWN = "# Fix the security vulnerabilities of Web\n\n## Goal\n";
const write = vi.fn(async () => undefined);

function view(props: Partial<Parameters<typeof SecurityView>[0]> = {}) {
  return render(<SecurityView projectId="p1" report={report()} apps={APPS} weeks={[]} accepted={[]} filter="prod" canScan={false} canAccept={false} {...props} />);
}

describe("fix prompt", () => {
  beforeEach(() => {
    mocks.fixPrompt.mockReset();
    mocks.fixPrompt.mockResolvedValue({ ok: true, data: MARKDOWN });
    write.mockClear();
    Object.defineProperty(navigator, "clipboard", { value: { writeText: write }, configurable: true });
  });
  afterEach(cleanup);

  it("is in the header for a reader and previews the prompt of the current filter", async () => {
    view();
    fireEvent.click(screen.getAllByRole("button", { name: "Copy fix prompt" })[0]);
    const preview = await screen.findByLabelText("Prompt preview");
    expect(preview).toHaveTextContent("## Goal");
    expect(mocks.fixPrompt).toHaveBeenCalledWith("p1", "prod", undefined);
    expect(screen.getByRole("button", { name: /Download \.md/ })).toBeEnabled();
  });

  it("copies the markdown and tells it", async () => {
    view();
    fireEvent.click(screen.getAllByRole("button", { name: "Copy fix prompt" })[0]);
    await screen.findByLabelText("Prompt preview");
    await act(async () => { fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Copy" })); });
    expect(write).toHaveBeenCalledWith(MARKDOWN);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Fix prompt copied"));
  });

  it("asks for one vulnerability from the detail panel", async () => {
    view({ report: report({ items: [finding({ id: "CVE-2026-40112" })] }) });
    const detail = screen.getByRole("complementary", { name: "Vulnerability detail" });
    fireEvent.click(within(detail).getByRole("button", { name: "Copy fix prompt" }));
    await screen.findByLabelText("Prompt preview");
    expect(mocks.fixPrompt).toHaveBeenCalledWith("p1", "all", "CVE-2026-40112");
  });

  it("shows the error when the platform refuses", async () => {
    mocks.fixPrompt.mockResolvedValue({ ok: false, error: "vulnerability not found" });
    view();
    fireEvent.click(screen.getAllByRole("button", { name: "Copy fix prompt" })[0]);
    expect(await screen.findByRole("alert")).toHaveTextContent("vulnerability not found");
    expect(within(screen.getByRole("dialog")).getByRole("button", { name: "Copy" })).toBeDisabled();
  });

  it("is not offered when nothing is vulnerable", () => {
    view({ report: report({ summary: { critical: 0, high: 0, medium: 0, low: 0, total: 0, in_production: 0, fixable: 0, median_days_to_fix: null }, items: [] }) });
    expect(screen.queryByRole("button", { name: "Copy fix prompt" })).toBeNull();
  });
});
