import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ replace: vi.fn(), refresh: vi.fn() }));
const actions = vi.hoisted(() => ({ setService: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => nav }));
vi.mock("../actions", () => actions);

import { SecretsSetup } from "./secrets-setup";

const show = (canConfigure = true) => render(<SecretsSetup projectId="p1" projectName="web" appId="a1" appName="web-api" canConfigure={canConfigure} />);

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("SecretsSetup", () => {
  it("explains the service instead of showing an empty table", () => {
    show();

    expect(screen.getByRole("heading", { name: "Secrets" })).toBeInTheDocument();
    expect(screen.getByText("Disabled")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "How it works" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Requirements" })).toBeInTheDocument();
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.getByRole("link", { name: "Services" })).toHaveAttribute("href", "/projects/p1/apps/a1/services");
  });

  it("enables the service and lands on it with a notice", async () => {
    actions.setService.mockResolvedValue({ ok: true, data: null });
    show();

    fireEvent.click(screen.getByRole("button", { name: "Enable Secrets" }));

    await waitFor(() => expect(actions.setService).toHaveBeenCalledWith("p1", "a1", "secrets", true));
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/projects/p1/apps/a1/services/secrets?notice=enabled"));
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("stays on the page and says why when enabling fails", async () => {
    actions.setService.mockResolvedValue({ ok: false, error: "no backend" });
    show();

    fireEvent.click(screen.getByRole("button", { name: "Enable Secrets" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("no backend");
    expect(nav.replace).not.toHaveBeenCalled();
  });

  it("does not let who lacks app.configure enable it", () => {
    show(false);

    expect(screen.getByRole("button", { name: "Enable Secrets" })).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent("app.configure");
  });
});
