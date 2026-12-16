import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { AccessCatalog } from "@/lib/permissions";
import { RolesCard, groupPermissions } from "./roles-card";

const access: AccessCatalog = {
  roles: [
    { id: "owner", label: "Owner", description: "All", permissions: ["org.manage", "connect.manage"], grantable_scopes: [] },
    { id: "admin", label: "Admin", description: "Most", permissions: ["org.manage"], grantable_scopes: [] },
  ],
  team_roles: [],
  domains: [{ id: "organization", label: "Organization" }, { id: "connect", label: "Connect" }],
  permissions: [
    { id: "org.manage", domain: "organization", title: "Manage people", description: "Invite and remove members. Does not reach Connect.", risk: "high" },
    { id: "connect.manage", domain: "connect", title: "Manage connections", description: "Add and remove code hosts and CI hosts.", risk: "critical" },
  ],
  scopes: [],
  default_scopes: [],
};

describe("RolesCard", () => {
  afterEach(cleanup);

  it("groups permissions by domain", () => {
    expect(groupPermissions(access).map((g) => g.label)).toEqual(["Organization", "Connect"]);
  });

  it("expands a permission to show its details and the roles holding it", () => {
    render(<RolesCard access={access} />);
    const [toggle] = screen.getAllByRole("button", { name: /connect\.manage/ });

    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByText("critical risk").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Owner").length).toBeGreaterThan(1);
  });
});
