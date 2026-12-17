import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SessionsCard } from "./sessions-card";
import { TokensCard } from "./tokens-card";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));
vi.mock("./actions", () => ({ revokeApiToken: vi.fn(), revokeBrowserSession: vi.fn() }));

const NOW = Date.parse("2026-12-01T00:00:00Z");

afterEach(cleanup);

describe("TokensCard", () => {
  it("shows the shared empty state when there is no token", () => {
    render(<TokensCard tokens={[]} now={NOW} scopes={[]} />);

    expect(screen.getByText("No tokens yet")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /new token/i })).toBeInTheDocument();
  });
});

describe("SessionsCard", () => {
  it("names the sign-out button after the browser it ends", () => {
    const session = { id: "s1", createdAt: new Date(NOW), updatedAt: new Date(NOW), expiresAt: new Date(NOW), ipAddress: "10.0.0.1", userAgent: "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0 Safari/537.36", current: false };
    render(<SessionsCard sessions={[session]} now={NOW} />);

    expect(screen.getByRole("button", { name: /^Sign out Chrome/ })).toBeInTheDocument();
  });
});
