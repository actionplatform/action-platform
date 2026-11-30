import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { InstanceHealthRow } from "@/lib/v1";
import { InstanceView } from "./instance-view";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock("./actions", () => ({ sendTestEmail: vi.fn() }));

const HEALTH: InstanceHealthRow = {
  status: "ok",
  database: true,
  migrations: true,
  workers: { light: true, deploy: true },
  version: "1.0.0",
  api: "1.0.0",
  queue: [],
  integrations: { smtp: { configured: true }, oauth_apps: [{ provider: "github", configured: true }] },
};

describe("InstanceView", () => {
  afterEach(cleanup);

  it("shows the organization what it relies on, and nothing of the deployment", () => {
    render(<InstanceView health={HEALTH} />);

    expect(screen.getByText("Queue")).toBeInTheDocument();
    expect(screen.getByText("github OAuth app")).toBeInTheDocument();
    expect(screen.queryByText("Workers")).toBeNull();
    expect(screen.queryByText("Sign in with Google")).toBeNull();
    expect(screen.queryByText(/Error reporting/)).toBeNull();
    expect(screen.queryByText(/Sending as/)).toBeNull();
  });
});
