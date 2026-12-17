import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { LiveSettingsPanel } from "./live-settings-panel";

vi.mock("./actions", () => ({ saveLiveSettings: vi.fn() }));

const project = { id: "p1", name: "acme/storefront" };
const initial = { enabled: true, audience: "team", detail: "logs" } as const;

describe("LiveSettingsPanel", () => {
  afterEach(cleanup);

  it("shows Live sharing and Role permissions to a project manager", () => {
    render(<LiveSettingsPanel project={project} initial={initial} canManage team={{ id: "t1", name: "Platform" }} />);
    expect(screen.getByRole("region", { name: "Live sharing" })).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "Share acme/storefront on the web" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Role permissions" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Team settings/ })).toHaveAttribute("href", "/organization/teams/t1");
  });

  it("lists every role with its access and says Viewer sees status only", () => {
    render(<LiveSettingsPanel project={project} initial={initial} canManage />);
    const viewer = screen.getByRole("row", { name: /Viewer/ });
    expect(viewer).toHaveTextContent("Status only");
    expect(screen.getByRole("row", { name: /Owner, Admin/ })).toHaveTextContent("All sharing projects");
    expect(screen.getByRole("link", { name: /Team settings/ })).toHaveAttribute("href", "/organization/teams");
  });

  it("shows nothing without project.manage", () => {
    const { container } = render(<LiveSettingsPanel project={project} initial={initial} canManage={false} />);
    expect(container).toBeEmptyDOMElement();
  });
});
