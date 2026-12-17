import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SessionsCard } from "./sessions-card";
import { TokensCard } from "./tokens-card";

let search = "";
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams(search) }));
vi.mock("./actions", () => ({ revokeApiToken: vi.fn(), revokeBrowserSession: vi.fn() }));

const NOW = Date.parse("2026-12-01T00:00:00Z");
const many = <T,>(n: number, make: (i: number) => T) => Array.from({ length: n }, (_, i) => make(i + 1));

afterEach(() => {
  cleanup();
  search = "";
});

describe("TokensCard", () => {
  const tokens = many(23, (i) => ({
    id: `t${i}`,
    name: `token-${i}`,
    scope: [],
    createdAt: new Date(NOW),
    expiresAt: new Date(NOW + 86_400_000),
    lastUsedAt: null,
    clients: [],
    organization: null,
    project: null,
    app: null,
  }));

  it("shows ten tokens a page and the range", () => {
    render(<TokensCard tokens={tokens as never} now={NOW} scopes={[]} />);

    expect(screen.getByText("token-10")).toBeInTheDocument();
    expect(screen.queryByText("token-11")).toBeNull();
    expect(screen.getByText("1–10 of 23 tokens")).toBeInTheDocument();
  });

  it("opens the page named in the URL", () => {
    search = "tokens_page=3";
    render(<TokensCard tokens={tokens as never} now={NOW} scopes={[]} />);

    expect(screen.getByText("token-23")).toBeInTheDocument();
    expect(screen.getByText("21–23 of 23 tokens")).toBeInTheDocument();
  });
});

describe("SessionsCard", () => {
  const sessions = many(12, (i) => ({ id: `s${i}`, createdAt: new Date(NOW), updatedAt: new Date(NOW), expiresAt: new Date(NOW), ipAddress: `10.0.0.${i}`, userAgent: null, current: i === 1 }));

  it("pages the browser sessions", () => {
    search = "sessions_page=2";
    render(<SessionsCard sessions={sessions} now={NOW} />);

    expect(screen.getByText(/10\.0\.0\.11 /)).toBeInTheDocument();
    expect(screen.queryByText(/10\.0\.0\.1 /)).toBeNull();
    expect(screen.getByText("11–12 of 12 sessions")).toBeInTheDocument();
  });
});
