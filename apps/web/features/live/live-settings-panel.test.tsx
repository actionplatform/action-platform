import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { LiveSettingsPanel } from "./live-settings-panel";

vi.mock("./actions", () => ({ saveLiveSettings: vi.fn() }));

const project = { id: "p1", name: "acme/storefront" };
const initial = { enabled: true, audience: "team", detail: "logs" } as const;

describe("LiveSettingsPanel", () => {
  afterEach(cleanup);

  it("shows the Live controls and the role table to a project manager", () => {
    render(<LiveSettingsPanel project={project} initial={initial} canManage />);
    expect(screen.getByRole("region", { name: "Live" })).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "Share acme/storefront on the web" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "What each role sees" })).toBeInTheDocument();
  });

  it("shows nothing without project.manage", () => {
    const { container } = render(<LiveSettingsPanel project={project} initial={initial} canManage={false} />);
    expect(container).toBeEmptyDOMElement();
  });
});
