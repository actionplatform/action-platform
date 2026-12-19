import { cleanup, render } from "@testing-library/react";
import { useEffect } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PageTransition } from "./page-transition";
import { ScopeProvider, useScope } from "./scope";

let pathname = "/a";
vi.mock("next/navigation", () => ({ usePathname: () => pathname }));

let mounts = 0;
function Probe() {
  useEffect(() => {
    mounts += 1;
  }, []);
  return <input data-testid="field" />;
}

describe("PageTransition", () => {
  afterEach(cleanup);

  it("keeps the children mounted across navigations", () => {
    mounts = 0;
    pathname = "/a";
    const { getByTestId, rerender } = render(<PageTransition><Probe /></PageTransition>);
    const field = getByTestId("field");
    pathname = "/b";
    rerender(<PageTransition><Probe /></PageTransition>);
    expect(getByTestId("field")).toBe(field);
    expect(mounts).toBe(1);
  });

  it("keeps the enter animation class after a navigation", () => {
    pathname = "/a";
    const { container, rerender } = render(<PageTransition><Probe /></PageTransition>);
    pathname = "/b";
    rerender(<PageTransition><Probe /></PageTransition>);
    expect(container.firstElementChild?.classList.contains("page-in")).toBe(true);
  });

  it("hides the page behind a loading state while the organization switches", () => {
    function Start() {
      const { setSwitchingTo } = useScope();
      useEffect(() => setSwitchingTo("o2"), [setSwitchingTo]);
      return null;
    }

    const { container, getByRole, queryByTestId } = render(
      <ScopeProvider>
        <Start />
        <PageTransition><Probe /></PageTransition>
      </ScopeProvider>,
    );

    expect(getByRole("status").textContent).toContain("Switching organization");
    expect(container.querySelector(".page-in")?.classList.contains("hidden")).toBe(true);
    expect(queryByTestId("field")).not.toBeNull();
  });

  it("shows the page when no organization is switching", () => {
    const { container, queryByRole } = render(
      <ScopeProvider>
        <PageTransition><Probe /></PageTransition>
      </ScopeProvider>,
    );

    expect(queryByRole("status")).toBeNull();
    expect(container.querySelector(".page-in")?.classList.contains("hidden")).toBe(false);
  });
});
