import { describe, expect, it, vi } from "vitest";

vi.mock("@/lib/session", () => ({ requireSession: vi.fn() }));
vi.mock("./approve", () => ({ DeviceApprove: () => null }));

import DevicePage from "./page";

describe("DevicePage", () => {
  it("ignores the user code in the url and starts with an empty input", async () => {
    const page = await (DevicePage as unknown as (p: { searchParams: Promise<{ user_code: string }> }) => Promise<{ props: object }>)({
      searchParams: Promise.resolve({ user_code: "ABCD-EFGH" }),
    });

    expect(page.props).toEqual({});
  });
});
