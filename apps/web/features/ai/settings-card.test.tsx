import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AiSettingsRow } from "@/lib/v1";
import { AiSettingsCard } from "./settings-card";

const saveAiSettings = vi.fn();
const removeAiKey = vi.fn();
vi.mock("./actions", () => ({
  saveAiSettings: (...args: unknown[]) => saveAiSettings(...args),
  removeAiKey: (...args: unknown[]) => removeAiKey(...args),
}));

function settings(over: Partial<AiSettingsRow> = {}): AiSettingsRow {
  return {
    enabled: false,
    available: false,
    provider: "xai",
    model: "",
    mode: "ci",
    effective_model: "grok-4.7",
    has_key: false,
    key_hint: null,
    monthly_token_limit: 0,
    usage: { month: "2026-11", input_tokens: 0, output_tokens: 0, calls: 0, total: 0 },
    providers: [{ name: "xai", models: ["grok-4.7", "grok-4.6"], default_model: "grok-4.7" }],
    updated_by: null,
    updated_at: null,
    ...over,
  };
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("AiSettingsCard", () => {
  it("sends the key once and never shows it back", async () => {
    saveAiSettings.mockResolvedValue({ ok: true, data: settings({ enabled: true, available: true, has_key: true, key_hint: "WXYZ" }) });
    render(<AiSettingsCard initial={settings()} canManage />);
    fireEvent.click(screen.getByRole("radio", { name: "On" }));
    fireEvent.change(screen.getByPlaceholderText("xai-…"), { target: { value: "xai-secretWXYZ" } });
    fireEvent.click(screen.getByRole("button", { name: /save/i }));

    await waitFor(() => expect(saveAiSettings).toHaveBeenCalledWith({ enabled: true, provider: "xai", model: "", mode: "ci", monthly_token_limit: 0, api_key: "xai-secretWXYZ" }));
    await screen.findByText(/ending in WXYZ/);
    expect(screen.queryByDisplayValue("xai-secretWXYZ")).toBeNull();
  });

  it("keeps the stored key when the field is left empty", async () => {
    saveAiSettings.mockResolvedValue({ ok: true, data: settings({ has_key: true, key_hint: "WXYZ" }) });
    render(<AiSettingsCard initial={settings({ has_key: true, key_hint: "WXYZ" })} canManage />);
    fireEvent.click(screen.getByRole("button", { name: /save/i }));

    await waitFor(() => expect(saveAiSettings).toHaveBeenCalledWith(expect.objectContaining({ api_key: null })));
  });

  it("shows the refusal", async () => {
    saveAiSettings.mockResolvedValue({ ok: false, error: "add an API key before enabling AI" });
    render(<AiSettingsCard initial={settings()} canManage />);
    fireEvent.click(screen.getByRole("button", { name: /save/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent("add an API key before enabling AI");
  });

  it("tells a member without the right only whether it is on", () => {
    render(<AiSettingsCard initial={settings({ enabled: true, available: true, has_key: true, usage: { month: "2026-11", input_tokens: 900, output_tokens: 100, calls: 2, total: 1000 } })} canManage={false} />);

    expect(screen.getByText("On — grok-4.7 · Fix with AI in CI mode")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /save/i })).toBeNull();
    expect(screen.getByText("1,000")).toBeInTheDocument();
  });

  it("shows whether Fix with AI's sandbox is ready and why not", () => {
    render(<AiSettingsCard initial={settings({ sandbox: { status: "unavailable", reason: "the worker has no docker CLI", isolation: "container", network: "" } })} canManage={false} />);
    expect(screen.getByText(/Unavailable — the worker has no docker CLI/)).toBeInTheDocument();
    cleanup();

    render(<AiSettingsCard initial={settings({ sandbox: { status: "ready", reason: "", isolation: "container", network: "" } })} canManage={false} />);
    expect(screen.getByText(/Ready · container/)).toBeInTheDocument();
  });

  it("says what network install and relock reach", () => {
    const network = "build, test and lint run with no network; install and relock reach the open network through the Docker network bridge, not only the package registries";
    render(<AiSettingsCard initial={settings({ sandbox: { status: "ready", reason: "", isolation: "container", network } })} canManage={false} />);
    expect(screen.getByText(network)).toBeInTheDocument();
  });

  it("offers sandbox mode only once a sandbox is ready, and says what each mode does", async () => {
    saveAiSettings.mockResolvedValue({ ok: true, data: settings({ mode: "sandbox", sandbox: { status: "ready", reason: "", isolation: "container", network: "" } }) });
    render(<AiSettingsCard initial={settings({ sandbox: { status: "unavailable", reason: "the worker has no docker CLI", isolation: "container", network: "" } })} canManage />);
    const group = screen.getByRole("radiogroup", { name: "Fix with AI mode" });
    expect(group).toHaveTextContent("CI");
    expect(group).not.toHaveTextContent("Sandbox");
    expect(screen.getByText(/nothing runs on the platform/)).toBeInTheDocument();
    expect(screen.getByText(/Sandbox mode is offered once a worker's sandbox is ready/)).toBeInTheDocument();
    cleanup();

    render(<AiSettingsCard initial={settings({ sandbox: { status: "ready", reason: "", isolation: "container", network: "" } })} canManage />);
    fireEvent.click(screen.getByRole("radio", { name: "Sandbox" }));
    expect(screen.getByText(/opens the pull request only when the app's tests pass there/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /save/i }));

    await waitFor(() => expect(saveAiSettings).toHaveBeenCalledWith(expect.objectContaining({ mode: "sandbox" })));
  });
});
