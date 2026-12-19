import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppContent, AppHeaderSlot } from "./app-chrome";

const path = vi.hoisted(() => ({ value: "/projects/p1/apps/a1" }));
vi.mock("next/navigation", () => ({ usePathname: () => path.value }));

const show = () => render(<><AppHeaderSlot projectId="p1" appId="a1"><header>app header</header></AppHeaderSlot><AppContent projectId="p1" appId="a1"><p>page</p></AppContent></>);

afterEach(() => {
  cleanup();
  path.value = "/projects/p1/apps/a1";
});

describe("app chrome", () => {
  it("keeps the app header on the app pages", () => {
    path.value = "/projects/p1/apps/a1/releases";
    show();

    expect(screen.getByText("app header")).toBeInTheDocument();
    expect(screen.getByText("page").parentElement).toHaveClass("mt-6");
  });

  it.each(["/projects/p1/apps/a1/services", "/projects/p1/apps/a1/services/secrets", "/projects/p1/apps/a1/services/secrets/runtime-tokens"])("drops it on %s", (route) => {
    path.value = route;
    show();

    expect(screen.queryByText("app header")).toBeNull();
    expect(screen.getByText("page").parentElement).not.toHaveClass("mt-6");
  });

  it("does not take a sibling route for Services", () => {
    path.value = "/projects/p1/apps/a1/services-extra";
    show();

    expect(screen.getByText("app header")).toBeInTheDocument();
  });
});
