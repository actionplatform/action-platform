import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChipList } from "./chip-list";

let search = "";
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams(search) }));

const names = Array.from({ length: 22 }, (_, i) => `user-${i + 1}`);

afterEach(() => {
  cleanup();
  search = "";
});

describe("ChipList", () => {
  it("renders nothing for an empty list", () => {
    const { container } = render(<ChipList id="github_outside" title="Outside accounts" items={[]} />);

    expect(container).toBeEmptyDOMElement();
  });

  it("pages the accounts under its own key", () => {
    search = "github_outside_page=2";
    render(<ChipList id="github_outside" title="Outside accounts" items={names} />);

    expect(screen.getByText("Outside accounts (22)")).toBeInTheDocument();
    expect(screen.getByText("user-11")).toBeInTheDocument();
    expect(screen.queryByText("user-1")).toBeNull();
    expect(screen.getByText("11–20 of 22 accounts")).toBeInTheDocument();
  });
});
