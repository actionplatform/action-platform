import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { usePaged } from "@/lib/use-paged";
import { ListFooter } from "./list-footer";

let search = "";
const replace = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  usePathname: () => "/list",
  useSearchParams: () => new URLSearchParams(search),
}));

const items = Array.from({ length: 25 }, (_, i) => `row-${i + 1}`);

function Sample({ rows = items, pageKey = "rows" }: { rows?: string[]; pageKey?: string }) {
  const page = usePaged(rows, pageKey);

  return (
    <>
      <ul>{page.items.map((r) => <li key={r}>{r}</li>)}</ul>
      <ListFooter paging={page} shown={page.items.length} noun={["row", "rows"]} pageKey={pageKey} />
    </>
  );
}

describe("ListFooter", () => {
  afterEach(() => {
    cleanup();
    replace.mockClear();
    search = "";
  });

  it("shows the first page and the range", () => {
    render(<Sample />);

    expect(screen.getAllByRole("listitem")).toHaveLength(10);
    expect(screen.getByText("1–10 of 25 rows")).toBeInTheDocument();
  });

  it("keeps the page in the URL under its own key", () => {
    render(<Sample />);
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));

    expect(replace).toHaveBeenCalledWith("/list?rows_page=2", { scroll: false });
  });

  it("reads the page from the URL", () => {
    search = "rows_page=3";
    render(<Sample />);

    expect(screen.getAllByRole("listitem")).toHaveLength(5);
    expect(screen.getByText("21–25 of 25 rows")).toBeInTheDocument();
  });

  it("clamps the page when the list shrinks", () => {
    search = "rows_page=3";
    render(<Sample rows={items.slice(0, 12)} />);

    expect(screen.getByText("11–12 of 12 rows")).toBeInTheDocument();
    expect(screen.getByText("2 / 2")).toBeInTheDocument();
  });

  it("resets to page 1 when the page size changes", () => {
    search = "rows_page=3";
    render(<Sample />);
    fireEvent.click(screen.getByRole("combobox", { name: "Items per page" }));
    fireEvent.click(screen.getByRole("option", { name: "25 per page" }));

    expect(replace).toHaveBeenCalledWith(expect.stringContaining("rows_page=1"), { scroll: false });
    expect(replace).toHaveBeenCalledWith(expect.stringContaining("rows_per=25"), { scroll: false });
  });

  it("hides itself while one page is enough", () => {
    render(<Sample rows={items.slice(0, 8)} />);

    expect(screen.queryByRole("button", { name: "Next page" })).toBeNull();
  });

  it("keeps two lists on one page apart", () => {
    search = "a_page=2&b_page=3";
    render(<><Sample pageKey="a" /><Sample pageKey="b" /></>);

    expect(screen.getByText("11–20 of 25 rows")).toBeInTheDocument();
    expect(screen.getByText("21–25 of 25 rows")).toBeInTheDocument();
  });
});
