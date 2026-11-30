import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace, push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p1",
  useSearchParams: () => new URLSearchParams(nav.search),
}));

import { AppSearch, SEARCH_DEBOUNCE_MS } from "./app-search";

const input = () => screen.getByRole("searchbox", { name: "Search apps" }) as HTMLInputElement;

beforeEach(() => {
  vi.useFakeTimers();
  nav.search = "";
  nav.replace.mockReset();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("AppSearch", () => {
  it("renders a labelled input with the placeholder", () => {
    render(<AppSearch />);
    expect(input()).toHaveAttribute("placeholder", "Search apps");
  });

  it("starts from the q in the URL", () => {
    nav.search = "q=billing";
    render(<AppSearch />);
    expect(input().value).toBe("billing");
  });

  it("debounces typing into ?q= and resets to page 1", () => {
    nav.search = "apps_page=3&apps_per=25";
    render(<AppSearch />);
    fireEvent.change(input(), { target: { value: "bil" } });
    act(() => { vi.advanceTimersByTime(SEARCH_DEBOUNCE_MS - 50); });
    expect(nav.replace).not.toHaveBeenCalled();
    fireEvent.change(input(), { target: { value: "bill" } });
    act(() => { vi.advanceTimersByTime(SEARCH_DEBOUNCE_MS); });
    expect(nav.replace).toHaveBeenCalledTimes(1);
    expect(nav.replace).toHaveBeenCalledWith("/projects/p1?apps_per=25&q=bill", { scroll: false });
  });

  it("clears the query on Escape right away", () => {
    nav.search = "q=web&apps_page=2";
    render(<AppSearch />);
    fireEvent.keyDown(input(), { key: "Escape" });
    expect(input().value).toBe("");
    expect(nav.replace).toHaveBeenCalledWith("/projects/p1", { scroll: false });
  });

  it("clears with the clear button", () => {
    nav.search = "q=web";
    render(<AppSearch />);
    fireEvent.click(screen.getByRole("button", { name: "Clear search" }));
    expect(input().value).toBe("");
    expect(nav.replace).toHaveBeenCalledWith("/projects/p1", { scroll: false });
  });

  it("keeps typing that lands while its own query comes back", () => {
    const { rerender } = render(<AppSearch />);
    fireEvent.change(input(), { target: { value: "bil" } });
    act(() => { vi.advanceTimersByTime(SEARCH_DEBOUNCE_MS); });
    expect(nav.replace).toHaveBeenLastCalledWith("/projects/p1?q=bil", { scroll: false });
    fireEvent.change(input(), { target: { value: "billing " } });
    nav.search = "q=bil";
    rerender(<AppSearch />);
    expect(input().value).toBe("billing ");
    act(() => { vi.advanceTimersByTime(SEARCH_DEBOUNCE_MS); });
    expect(nav.replace).toHaveBeenLastCalledWith("/projects/p1?q=billing", { scroll: false });
  });

  it("keeps a trailing space after its own query comes back", () => {
    const { rerender } = render(<AppSearch />);
    fireEvent.change(input(), { target: { value: "web " } });
    act(() => { vi.advanceTimersByTime(SEARCH_DEBOUNCE_MS); });
    nav.search = "q=web";
    rerender(<AppSearch />);
    expect(input().value).toBe("web ");
  });

  it("follows the URL when it changes from outside", () => {
    nav.search = "q=web";
    const { rerender } = render(<AppSearch />);
    nav.search = "q=api";
    rerender(<AppSearch />);
    expect(input().value).toBe("api");
    act(() => { vi.advanceTimersByTime(SEARCH_DEBOUNCE_MS); });
    expect(nav.replace).not.toHaveBeenCalled();
  });
});
