import { renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { usePaged } from "./use-paged";

let search = "";
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams(search) }));

const items = Array.from({ length: 25 }, (_, i) => i + 1);

describe("usePaged", () => {
  it("starts on the first page of ten", () => {
    search = "";
    const { result } = renderHook(() => usePaged(items));
    expect(result.current).toMatchObject({ total: 25, page: 1, per: 10 });
    expect(result.current.items).toEqual(items.slice(0, 10));
  });

  it("reads page and per from the query", () => {
    search = "page=2&per=5";
    const { result } = renderHook(() => usePaged(items));
    expect(result.current.items).toEqual([6, 7, 8, 9, 10]);
  });

  it("reads a keyed table's own params", () => {
    search = "page=3&grants_page=2&grants_per=20";
    const { result } = renderHook(() => usePaged(items, "grants"));
    expect(result.current.items).toEqual([21, 22, 23, 24, 25]);
  });

  it("clamps a page past the end to the last page", () => {
    search = "page=9";
    const { result } = renderHook(() => usePaged(items));
    expect(result.current).toMatchObject({ page: 3, items: [21, 22, 23, 24, 25] });
  });

  it("stays on page 1 for an empty list", () => {
    search = "page=4";
    const { result } = renderHook(() => usePaged([] as number[]));
    expect(result.current).toMatchObject({ page: 1, items: [], total: 0 });
  });
});
