import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SourceHost } from "@/lib/source-host-kinds";

const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace, refresh: vi.fn() }),
  usePathname: () => "/connect/git",
  useSearchParams: () => new URLSearchParams(nav.search),
}));
vi.mock("./actions", () => ({ changeHostOwner: vi.fn(), createHost: vi.fn(), deleteHost: vi.fn(), rotateHostToken: vi.fn() }));

import { SourceHosts } from "./source-hosts";

function host(n: number): SourceHost {
  return { id: `h${n}`, organizationId: "o1", kind: "gitlab", name: `acme-${n}`, baseUrl: null, username: null, defaultOwner: null, authKind: "oauth", login: "ana", createdAt: new Date("2026-11-01") };
}

const hosts = Array.from({ length: 12 }, (_, i) => host(i + 1));

beforeEach(() => {
  nav.search = "";
  nav.replace.mockReset();
});

afterEach(cleanup);

describe("SourceHosts paging", () => {
  it("shows ten hosts and the range", () => {
    render(<SourceHosts hosts={hosts} canManage={false} />);
    expect(screen.getByText("1–10 of 12 hosts")).toBeInTheDocument();
    expect(screen.queryAllByText("acme-11")).toHaveLength(0);
  });

  it("shows the rest on page two and clamps beyond it", () => {
    nav.search = "hosts_page=5";
    render(<SourceHosts hosts={hosts} canManage={false} />);
    expect(screen.getByText("11–12 of 12 hosts")).toBeInTheDocument();
    expect(screen.getAllByText("acme-11").length).toBeGreaterThan(0);
  });

  it("writes the next page to the URL", () => {
    render(<SourceHosts hosts={hosts} canManage={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(nav.replace).toHaveBeenCalledWith("/connect/git?hosts_page=2", { scroll: false });
  });
});
