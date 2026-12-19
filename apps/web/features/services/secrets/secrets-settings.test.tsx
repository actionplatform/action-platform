import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ replace: vi.fn(), refresh: vi.fn() }));
const actions = vi.hoisted(() => ({ setService: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => nav }));
vi.mock("../actions", () => actions);

import { SecretsSettings, type SecretsSettingsProps } from "./secrets-settings";

const show = (over: Partial<SecretsSettingsProps> = {}) => render(<SecretsSettings projectId="p1" appId="a1" canConfigure canBackend secrets={0} scopes={0} {...over} />);

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("SecretsSettings", () => {
  it("has General, Configuration and Danger zone sections", () => {
    show({ secrets: 18, scopes: 2 });

    expect(screen.getByRole("heading", { name: "General" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Configuration" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Danger zone" })).toBeInTheDocument();
    expect(screen.getByText(/keeps 18 secrets in 2 scopes/)).toBeInTheDocument();
    expect(screen.getByText(/secrets = "platform"/)).toBeInTheDocument();
  });

  it("links the backend connection to who can manage it", () => {
    show();

    expect(screen.getByRole("link", { name: "Manage the backend connection" })).toHaveAttribute("href", "/connect/secrets");
  });

  it("says who connects the backend to everyone else", () => {
    show({ canBackend: false });

    expect(screen.queryByRole("link", { name: "Manage the backend connection" })).toBeNull();
    expect(screen.getByText(/connect\.manage/)).toBeInTheDocument();
  });

  it("asks for confirmation, disables the service and lands on the catalog", async () => {
    actions.setService.mockResolvedValue({ ok: true, data: null });
    show();

    fireEvent.click(screen.getByRole("button", { name: "Disable Secrets" }));
    expect(actions.setService).not.toHaveBeenCalled();

    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Disable Secrets" }));

    await waitFor(() => expect(actions.setService).toHaveBeenCalledWith("p1", "a1", "secrets", false));
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/projects/p1/apps/a1/services?notice=disabled"));
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("keeps the dialog open and shows the refusal", async () => {
    actions.setService.mockResolvedValue({ ok: false, error: "the app still keeps 1 secret(s)" });
    show();

    fireEvent.click(screen.getByRole("button", { name: "Disable Secrets" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Disable Secrets" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("still keeps 1 secret");
    expect(nav.replace).not.toHaveBeenCalled();
  });

  it("blocks disabling while the app keeps secrets and says nothing is deleted", () => {
    show({ secrets: 3 });

    expect(screen.getByRole("button", { name: "Disable Secrets" })).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent("Delete them before disabling");
    expect(screen.getByText(/Nothing is deleted for you/)).toBeInTheDocument();
  });

  it("hides the danger zone from who lacks app.configure", () => {
    show({ canConfigure: false });

    expect(screen.queryByRole("heading", { name: "Danger zone" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Disable Secrets" })).toBeNull();
  });
});
