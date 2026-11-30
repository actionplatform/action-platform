import { render } from "@testing-library/react";
import { useEffect } from "react";
import { describe, expect, it, vi } from "vitest";
import { PageTransition } from "./page-transition";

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
});
