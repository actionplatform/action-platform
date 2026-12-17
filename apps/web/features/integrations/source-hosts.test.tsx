import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SourceHost } from "@/lib/source-host-kinds";
import { SourceHosts } from "./source-hosts";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), replace: vi.fn() }), usePathname: () => "/x", useSearchParams: () => new URLSearchParams() }));
vi.mock("./actions", () => ({ changeHostOwner: vi.fn(), createHost: vi.fn(), deleteHost: vi.fn(), rotateHostToken: vi.fn() }));

const HOST: SourceHost = { id: "h1", organizationId: "o1", kind: "gitlab", name: "acme", baseUrl: null, username: null, defaultOwner: null, authKind: "oauth", login: "ana", createdAt: new Date("2026-11-01") };

describe("SourceHosts", () => {
  afterEach(cleanup);

  it("says who checks the host's permissions when the probe was not run", () => {
    render(<SourceHosts hosts={[HOST]} canManage={false} />);
    fireEvent.click(screen.getAllByRole("button", { expanded: false })[0]);
    expect(screen.getAllByText("Owners and admins check what this account may do on the host.").length).toBeGreaterThan(0);
    expect(screen.queryByText(/Access check failed/)).not.toBeInTheDocument();
  });
});
