import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { CiHost } from "@/lib/ci-kinds";
import { CiHosts } from "./ci-hosts";

const search = vi.hoisted(() => ({ value: "" }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), replace: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams(search.value) }));
vi.mock("./actions", () => ({ createCiHost: vi.fn(), deleteCiHost: vi.fn(), testCiHost: vi.fn() }));

const HOST: CiHost = { id: "c1", kind: "jenkins", name: "Jenkins", baseUrl: "https://ci.acme.io", username: "ada", createdAt: new Date("2026-11-01") };

describe("CiHosts", () => {
  afterEach(() => {
    cleanup();
    search.value = "";
  });

  it("offers Test only to whoever manages the organization", () => {
    render(<CiHosts hosts={[HOST]} canManage />);
    expect(screen.getByRole("button", { name: "Test Jenkins" })).toBeInTheDocument();
    cleanup();
    render(<CiHosts hosts={[HOST]} canManage={false} />);
    expect(screen.queryByRole("button", { name: "Test Jenkins" })).not.toBeInTheDocument();
    expect(screen.getByText("https://ci.acme.io")).toBeInTheDocument();
  });

  it("pages the servers under its own key", () => {
    const hosts = Array.from({ length: 12 }, (_, i) => ({ ...HOST, id: `c${i + 1}`, name: `Server ${i + 1}` }));
    search.value = "servers_page=2";
    render(<CiHosts hosts={hosts} canManage />);

    expect(screen.getByText("Server 11")).toBeInTheDocument();
    expect(screen.queryByText("Server 1")).toBeNull();
    expect(screen.getByText("11–12 of 12 servers")).toBeInTheDocument();
  });
});
