import { cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ViewerZone, ZONE_COOKIE } from "./viewer-zone";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

function zoneIs(name: string) {
  vi.spyOn(Intl, "DateTimeFormat").mockImplementation(
    () => ({ resolvedOptions: () => ({ timeZone: name }) }) as unknown as Intl.DateTimeFormat,
  );
}

describe("ViewerZone", () => {
  beforeEach(() => {
    refresh.mockClear();
    document.cookie = `${ZONE_COOKIE}=; path=/; max-age=0`;
  });
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("stores the viewer's zone and refreshes when the server used another", () => {
    zoneIs("America/Sao_Paulo");
    render(<ViewerZone />);
    expect(document.cookie).toContain(`${ZONE_COOKIE}=America%2FSao_Paulo`);
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("does nothing when the server already used the viewer's zone", () => {
    zoneIs("America/Sao_Paulo");
    render(<ViewerZone current="America/Sao_Paulo" />);
    expect(refresh).not.toHaveBeenCalled();
    expect(document.cookie).not.toContain(ZONE_COOKIE);
  });
});
