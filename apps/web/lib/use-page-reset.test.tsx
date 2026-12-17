import { renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useResetPage } from "./use-page-reset";

const replace = vi.fn();
let search = "";
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  usePathname: () => "/projects",
  useSearchParams: () => new URLSearchParams(search),
}));

describe("useResetPage", () => {
  beforeEach(() => replace.mockClear());

  it("leaves the URL alone on the first render", () => {
    search = "projects_page=3";
    renderHook(({ q }) => useResetPage("projects", q), { initialProps: { q: "a" } });
    expect(replace).not.toHaveBeenCalled();
  });

  it("drops the page when a filter changes", () => {
    search = "projects_page=3&projects_per=18";
    const { rerender } = renderHook(({ q }) => useResetPage("projects", q), { initialProps: { q: "a" } });
    rerender({ q: "b" });
    expect(replace).toHaveBeenCalledWith("/projects?projects_per=18", { scroll: false });
  });

  it("does nothing when the filter is unchanged or the page is already first", () => {
    search = "projects_page=3";
    const { rerender } = renderHook(({ q }) => useResetPage("projects", q), { initialProps: { q: "a" } });
    rerender({ q: "a" });
    expect(replace).not.toHaveBeenCalled();
    search = "";
    rerender({ q: "b" });
    expect(replace).not.toHaveBeenCalled();
  });
});
