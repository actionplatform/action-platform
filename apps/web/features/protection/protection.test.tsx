import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Protection } from "@/lib/protection";
import { enforceOf, rulesLine, settingOf, summaryOf, weakens } from "./model";
import { ProtectionPanel } from "./protection-panel";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

const setProtection = vi.fn();
const applyProtection = vi.fn();
const readProtection = vi.fn();
vi.mock("./actions", () => ({
  setProtection: (...args: unknown[]) => setProtection(...args),
  applyProtection: (...args: unknown[]) => applyProtection(...args),
  readProtection: (...args: unknown[]) => readProtection(...args),
  checkProtection: vi.fn(),
}));

const jobLog = { lines: [], finished: false, status: "queued", noWorker: null as string | null };
vi.mock("@/features/jobs", () => ({ useJobLog: (id: string | null) => (id ? jobLog : { ...jobLog, finished: true, status: "unknown" }) }));

function protection(over: Partial<Protection> = {}): Protection {
  return {
    enforce: true,
    source: "app",
    organization_default: false,
    branches: [],
    checked_at: "2026-11-25T10:00:00",
    applied_at: "2026-11-25T10:00:00",
    job_id: null,
    state: {
      host: "github",
      active: true,
      branches: ["main", "develop"],
      checks: ["gitflow", "conventional-commit"],
      bypass: "GitHub App action-platform",
      drift: [],
      error: null,
      changed_by: null,
      rules: [
        { rule: "direct_push", label: "Direct push blocked", mode: "native", detail: "changes reach the branch only through a pull request" },
        { rule: "branch_names", label: "Branch names", mode: "check", detail: "the required `gitflow` check refuses the pull request" },
        { rule: "commit_messages", label: "Conventional Commits", mode: "inactive", detail: "no check" },
      ],
    },
    ...over,
  } as Protection;
}

describe("protection model", () => {
  it("maps the setting both ways", () => {
    expect(settingOf({ enforce: true, source: "organization" })).toBe("default");
    expect(settingOf({ enforce: false, source: "app" })).toBe("off");
    expect(enforceOf("default")).toBeNull();
    expect(enforceOf("on")).toBe(true);
  });

  it("knows which setting stops enforcing", () => {
    expect(weakens({ enforce: true, organization_default: false }, "off")).toBe(true);
    expect(weakens({ enforce: true, organization_default: false }, "default")).toBe(true);
    expect(weakens({ enforce: true, organization_default: true }, "default")).toBe(false);
    expect(weakens({ enforce: false, organization_default: false }, "off")).toBe(false);
    expect(weakens({ enforce: true, organization_default: false }, "on")).toBe(false);
  });

  it("never claims protection the host did not accept", () => {
    expect(summaryOf(protection({ state: { ...protection().state!, error: "GitHub refused rulesets", active: false } })).label).toBe("Not active");
    expect(summaryOf(protection({ state: null })).label).toBe("Pending");
    expect(summaryOf(protection({ state: { ...protection().state!, error: "the GitHub App lacks a permission" } })).label).toBe("Not kept");
    expect(summaryOf(protection({ enforce: false })).label).toBe("Not enforced");
    expect(summaryOf(protection({ state: { ...protection().state!, active: false, error: "x", unavailable: "plan" } })).label).toBe("Not available");
    expect(summaryOf(protection()).label).toBe("Partly active");
  });
});

describe("rules line", () => {
  it("counts in plain words and omits what is zero", () => {
    expect(rulesLine(protection().state!)).toBe("3 rules · 1 active on GitHub · 1 via required checks · 1 off");
    const rules = protection().state!.rules.filter((r) => r.mode !== "check");
    expect(rulesLine({ ...protection().state!, rules })).toBe("2 rules · 1 active on GitHub · 1 off");
    expect(rulesLine({ ...protection().state!, rules: [rules[0]] })).toBe("1 rule · 1 active on GitHub");
  });
});

describe("ProtectionPanel", () => {
  afterEach(() => { cleanup(); setProtection.mockReset(); });

  it("shows each rule's state in words, not colour alone", () => {
    render(<ProtectionPanel projectId="p" appId="a" initial={protection()} canEdit canDisable />);
    expect(screen.getByText("Enforced by the host")).toBeInTheDocument();
    expect(screen.getByText("Required check")).toBeInTheDocument();
    expect(screen.getByText("Not active")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "On" })).toHaveAttribute("aria-checked", "true");
  });

  it("says in place what the switch did", async () => {
    setProtection.mockResolvedValue({ ok: true, data: protection({ enforce: false, source: "app", state: null }) });
    render(<ProtectionPanel projectId="p" appId="a" initial={protection()} canEdit canDisable />);
    fireEvent.click(screen.getByRole("radio", { name: "Off" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("no longer enforced"));
    expect(setProtection).toHaveBeenCalledWith("p", "a", false);
    expect(screen.getByRole("radio", { name: "Off" })).toHaveAttribute("aria-checked", "true");
  });

  it("keeps the setting and links the request when the change waits for an approval", async () => {
    setProtection.mockResolvedValue({ ok: true, held: { approval: "r8", message: "waiting for approval: r8" } });
    render(<ProtectionPanel projectId="p" appId="a" initial={protection()} canEdit canDisable />);
    fireEvent.click(screen.getByRole("radio", { name: "Off" }));
    const notice = await screen.findByRole("status", { name: "Waiting for approval" });
    expect(notice.querySelector("a")).toHaveAttribute("href", "/approvals/r8");
    expect(screen.getByRole("radio", { name: "On" })).toHaveAttribute("aria-checked", "true");
    expect(screen.queryByText(/no longer enforced/)).toBeNull();
  });

  it("offers the action that removes the reason, never a token field", () => {
    const failed = { ...protection().state!, active: false, error: "the GitHub App ap-acme is not installed on acme/demo", fix: { label: "Install ap-acme", url: "https://github.com/apps/ap-acme/installations/new" } };
    render(<ProtectionPanel projectId="p" appId="a" initial={protection({ state: failed })} canEdit canDisable />);
    expect(screen.getByRole("link", { name: "Install ap-acme" })).toHaveAttribute("href", "https://github.com/apps/ap-acme/installations/new");
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
    cleanup();
    const missing = { ...failed, fix: { label: "Create the GitHub App", url: "/settings" } };
    render(<ProtectionPanel projectId="p" appId="a" initial={protection({ state: missing })} canEdit canDisable />);
    expect(screen.getByRole("link", { name: "Create the GitHub App" })).toHaveAttribute("href", "/settings");
  });

  it("queues Apply now and shows the host's answer once the job finished", async () => {
    applyProtection.mockResolvedValue({ ok: true, data: protection({ job_id: "j1" }) });
    readProtection.mockResolvedValue({ ok: true, data: protection({ applied_at: "2026-11-28T10:00:00" }) });
    const { rerender } = render(<ProtectionPanel projectId="p" appId="a" initial={protection()} canEdit canDisable />);
    fireEvent.click(screen.getByRole("button", { name: "Apply now" }));
    await waitFor(() => expect(screen.getByText("Queued — it runs in a moment.")).toBeInTheDocument());
    expect(applyProtection).toHaveBeenCalledWith("p", "a");
    expect(readProtection).not.toHaveBeenCalled();
    jobLog.finished = true;
    jobLog.status = "done";
    rerender(<ProtectionPanel projectId="p" appId="a" initial={protection()} canEdit canDisable />);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Applied on the code host."));
    expect(readProtection).toHaveBeenCalledWith("p", "a");
  });

  it("hides the switch and Apply from someone who cannot configure", () => {
    render(<ProtectionPanel projectId="p" appId="a" initial={protection()} canEdit={false} canDisable={false} />);
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Apply now" })).not.toBeInTheDocument();
  });

  it("lets someone without project.manage turn it on but not off", () => {
    render(<ProtectionPanel projectId="p" appId="a" initial={protection()} canEdit canDisable={false} />);
    expect(screen.getByRole("radio", { name: "Off" })).toBeDisabled();
    expect(screen.getByRole("radio", { name: /Organization default/ })).toBeDisabled();
    expect(screen.getByText(/Turning enforcement off needs a maintainer/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("radio", { name: "Off" }));
    expect(setProtection).not.toHaveBeenCalled();
    cleanup();
    render(<ProtectionPanel projectId="p" appId="a" initial={protection({ enforce: false })} canEdit canDisable={false} />);
    expect(screen.getByRole("radio", { name: "On" })).toBeEnabled();
    expect(screen.queryByText(/Turning enforcement off needs a maintainer/)).not.toBeInTheDocument();
  });

  it("filters the rules list by the count clicked", () => {
    render(<ProtectionPanel projectId="p" appId="a" initial={protection()} canEdit canDisable />);
    expect(screen.getByText("Branch names")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "1 off" }));
    expect(screen.getByText("Conventional Commits")).toBeInTheDocument();
    expect(screen.queryByText("Branch names")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "1 off" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", { name: "1 off" }));
    expect(screen.getByText("Branch names")).toBeInTheDocument();
  });

  it("says plainly when the plan cannot have rules and hides what cannot work", () => {
    const refused = { ...protection().state!, active: false, error: "Not available: private repositories on GitHub Free can't have rulesets.", unavailable: "plan", rules: [] };
    render(<ProtectionPanel projectId="p" appId="a" initial={protection({ state: refused })} canEdit canDisable />);
    expect(screen.getByText("Not available: private repositories on GitHub Free can't have rulesets.")).toBeInTheDocument();
    expect(screen.getByText(/make the repository public/)).toBeInTheDocument();
    expect(screen.getByText(/upgrade the organization to GitHub Team/)).toBeInTheDocument();
    expect(screen.getByText(/direct pushes are not blocked/)).toBeInTheDocument();
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Apply now" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Check again" })).toBeInTheDocument();
    expect(screen.queryByText(/Not applied/)).not.toBeInTheDocument();
  });

  it("names the organization default in words", () => {
    render(<ProtectionPanel projectId="p" appId="a" initial={protection({ source: "organization", organization_default: false })} canEdit canDisable />);
    expect(screen.getByRole("radio", { name: /Organization default/ })).toBeInTheDocument();
  });
});
