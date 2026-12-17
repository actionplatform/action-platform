import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { DeployTargetList } from "@/lib/v1";

vi.mock("./actions", () => ({ addDeployTarget: vi.fn(), updateDeployTarget: vi.fn(), removeDeployTarget: vi.fn(), startChangeRun: vi.fn(), migrateName: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));

import { DeployTargetsPanel } from "./deploy-targets-panel";

const list: DeployTargetList = {
  targets: [],
  kinds: [{ kind: "vault", label: "Vault", source: "plugin", plugin: "vault", connected: false, reason: "Connect Vault first.", overlay: null, icon: null, description: "" }],
  scopes: ["dev"],
  guarded_scopes: [],
  runners: ["platform"],
  overlaps: {},
  pending: false,
};

describe("DeployTargetsPanel disabled actions", () => {
  afterEach(cleanup);

  it("explains why Add target is disabled when no deploy kind is connected", () => {
    render(<DeployTargetsPanel projectId="p1" appId="a1" data={list} can grants={{ "app.configure": true, "app.flow": true, "app.release": true, "app.sync": true, "org.manage": false } as never} flow={{ defaultMode: "manual", scopes: [] } as never} />);

    const add = screen.getByRole("button", { name: "Add target" });
    expect(add).toBeDisabled();
    expect(add).toHaveAttribute("title", expect.stringMatching(/connect a plugin/i));
  });
});
