import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { CiHost } from "@/lib/ci-kinds";
import { CiHosts } from "./ci-hosts";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));
vi.mock("./actions", () => ({ createCiHost: vi.fn(), deleteCiHost: vi.fn(), testCiHost: vi.fn() }));

const HOST: CiHost = { id: "c1", kind: "jenkins", name: "Jenkins", baseUrl: "https://ci.acme.io", username: "ada", createdAt: new Date("2026-11-01") };

describe("CiHosts actions", () => {
  afterEach(cleanup);

  it("names each server's actions menu after the server", () => {
    render(<CiHosts hosts={[HOST]} canManage />);

    expect(screen.getByRole("button", { name: "Actions for Jenkins" })).toHaveAttribute("aria-haspopup", "menu");
  });
});
