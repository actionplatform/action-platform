import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { finding, report, APPS } from "./fixtures";
import { SecurityView } from "./security-view";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p1/security",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("./actions", () => ({ scanProject: vi.fn(), acceptRisk: vi.fn(), fixPrompt: vi.fn(), openFixPr: vi.fn(), fixJob: vi.fn() }));
vi.mock("@/features/ai-fix", () => ({ FixWithAiButton: ({ appId, pullRequest }: { appId: string; pullRequest?: number }) => <button type="button">Fix with AI {appId}{pullRequest ? ` on PR #${pullRequest}` : ""}</button> }));
vi.mock("@/features/jobs", () => ({ LiveLog: () => null }));

function view(item: ReturnType<typeof finding>, aiFix = true, aiFixUnavailable?: string) {
  return render(<SecurityView projectId="p1" report={report({ items: [item] })} apps={APPS} weeks={[]} accepted={[]} filter="all" canScan={false} canAccept={false} canOpenPr aiFix={aiFix} aiFixUnavailable={aiFixUnavailable} />);
}

describe("Fix with AI on a finding", () => {
  afterEach(cleanup);

  it("is offered when no fixed version exists", () => {
    view(finding({ fixed_in: null }));

    expect(screen.getByRole("button", { name: "Fix with AI a1" })).toBeInTheDocument();
  });

  it("is offered for an ecosystem the dependency bump does not fix", () => {
    view(finding({ ecosystem: "Go", fixed_in: "1.2.3" }));

    expect(screen.getByRole("button", { name: "Fix with AI a1" })).toBeInTheDocument();
  });

  it("is offered next to Open fix PR when the dependency bump can fix it", () => {
    view(finding());

    expect(screen.getByRole("button", { name: "Fix with AI a1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Open fix PR/ })).toBeInTheDocument();
  });

  it("starts on the open fix pull request when the app has one", () => {
    const item = finding();
    view({ ...item, apps: item.apps.map((a) => ({ ...a, fix_pr: { number: 42, url: "https://github.com/acme/demo/pull/42" } })) });

    expect(screen.getByRole("button", { name: "Fix with AI a1 on PR #42" })).toBeInTheDocument();
  });

  it("is not offered when AI is off, and says why when it knows", () => {
    view(finding({ fixed_in: null }), false);
    expect(screen.queryByRole("button", { name: /Fix with AI/ })).toBeNull();
  });

  it("says why when the risk is accepted", () => {
    view(finding({ accepted_risk: { reason: "r", until: null } as never }));

    expect(screen.queryByRole("button", { name: /Fix with AI/ })).toBeNull();
    expect(screen.getByRole("note")).toHaveTextContent("the risk is accepted");
  });

  it("says why it is unavailable instead of hiding", () => {
    view(finding({ fixed_in: null }), false, "No API key saved.");

    expect(screen.queryByRole("button", { name: /Fix with AI/ })).toBeNull();
    expect(screen.getByRole("note")).toHaveTextContent("Fix with AI: No API key saved.");
    expect(screen.getByRole("link", { name: "Open Settings, AI" })).toHaveAttribute("href", "/settings?tab=ai");
  });
});
