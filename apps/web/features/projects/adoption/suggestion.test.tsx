import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { AdoptionView } from "./adoption-view";
import type { AdoptionRow } from "./model";
import { proposalOf, settingOf } from "./suggestion";

const startInstall = vi.fn(async () => ({ ok: true, data: { job: "j1" } }));
vi.mock("./actions", () => ({ adoptionPrompt: vi.fn(), startInstall: (...args: unknown[]) => startInstall(...(args as [])), installJob: vi.fn(async () => ({ ok: true, data: { status: "queued", result: null, error: null } })) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), replace: vi.fn() }), usePathname: () => "/x", useSearchParams: () => new URLSearchParams() }));

const value = {
  summary: "A Maven service built on Jenkins.",
  type: { value: "library", why: "Published jar.", confidence: 0.7, evidence: ["pom.xml"] },
  language: { value: "java", why: "Maven project.", confidence: 0.95, evidence: ["pom.xml"] },
  ci: { value: "jenkins", why: "The pipeline is a Jenkinsfile.", confidence: 0.9, evidence: ["Jenkinsfile"] },
  deploy_targets: [{ kind: "docker", why: "docker push in the Image stage.", confidence: 0.8, evidence: ["Jenkinsfile"] }],
  build: [{ step: "build", command: "mvn -B package", why: "Build stage.", evidence: ["Jenkinsfile"] }],
  ci_jobs: [{ file: "Jenkinsfile", job: "Image", platform_check: "none", keep: true, why: "Publishing stays.", evidence: ["Jenkinsfile"] }],
};

vi.mock("@/features/ai", () => ({
  AiSuggestion: ({ available, onResult, children }: { available: boolean; onResult: (r: { value: Record<string, unknown> }) => void; children: (r: { value: Record<string, unknown> }) => ReactNode }) =>
    available ? (
      <div>
        <button type="button" onClick={() => onResult({ value })}>Suggest with AI</button>
        {children({ value })}
      </div>
    ) : null,
  AiUnavailable: ({ reason }: { reason: string }) => <p role="note">{reason}</p>,
}));

const rows: AdoptionRow[] = [{ app_id: "a-orders", name: "orders", registry_id: "r-orders", state: "missing", language: null, ci: null }];
const types = [{ id: "web", label: "Web" }, { id: "library", label: "Library" }];

beforeAll(() => {
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("settingOf", () => {
  it("takes type, language and CI with their reasons and nothing else", () => {
    const { patch, rationale } = settingOf(proposalOf({ ...value, type: null }));

    expect(patch).toEqual({ language: "java", ci: "jenkins" });
    expect(Object.keys(rationale)).toEqual(["language", "ci"]);
  });
});

describe("Suggest with AI in adoption settings", () => {
  it("is not offered while AI is off", () => {
    render(<AdoptionView projectId="p1" rows={rows} canManage options={{ types }} />);
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));

    expect(screen.queryByRole("button", { name: "Suggest with AI" })).toBeNull();
  });

  it("names why it is not offered", () => {
    render(<AdoptionView projectId="p1" rows={rows} canManage options={{ types }} aiReason="No API key saved." />);
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));

    expect(screen.getByRole("note")).toHaveTextContent("No API key saved.");
  });

  it("prefills the settings with the reason for each, and the dry run sends the edited values", async () => {
    render(<AdoptionView projectId="p1" rows={rows} canManage options={{ types }} ai />);
    fireEvent.click(screen.getByRole("button", { name: /continue to settings/i }));
    fireEvent.click(screen.getByRole("button", { name: "Suggest with AI" }));

    expect(screen.getByRole("combobox", { name: "Language for orders" })).toHaveTextContent("java");
    expect(screen.getByRole("combobox", { name: "CI for orders" })).toHaveTextContent("Jenkins");
    expect(screen.getByText(/AI, 90%: The pipeline is a Jenkinsfile/)).toBeInTheDocument();
    expect(screen.getByText(/stays as is/)).toBeInTheDocument();
    expect(screen.getByText(/The install does not add them/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("combobox", { name: "Type for orders" }));
    fireEvent.click(screen.getByRole("option", { name: "Web" }));
    fireEvent.click(screen.getByRole("button", { name: /preview plans/i }));

    await waitFor(() =>
      expect(startInstall).toHaveBeenCalledWith("p1", { apps: [{ app_id: "a-orders", type: "web", language: "java", ci: "jenkins" }], code: "platform", dry_run: true }),
    );
  });
});
