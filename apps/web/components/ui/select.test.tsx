import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { filterOptions, Select, type SelectOption } from "./select";

const options: SelectOption[] = [
  { value: "", label: "All apps" },
  { value: "a1", label: "stackin-api" },
  { value: "a2", label: "stackin-frontend" },
  { value: "a3", label: "Docs Site" },
];

afterEach(cleanup);

describe("filterOptions", () => {
  it("keeps every option for an empty query", () => {
    expect(filterOptions(options, "  ")).toEqual(options);
  });

  it("matches every word of the query in the label, ignoring case", () => {
    expect(filterOptions(options, "STACKIN").map((o) => o.value)).toEqual(["a1", "a2"]);
    expect(filterOptions(options, "stackin front").map((o) => o.value)).toEqual(["a2"]);
    expect(filterOptions(options, "site docs").map((o) => o.value)).toEqual(["a3"]);
    expect(filterOptions(options, "nothing")).toEqual([]);
  });
});

describe("Select with search", () => {
  const setup = (value = "") => {
    const onChange = vi.fn();
    render(<Select aria-label="App" searchable searchLabel="Search apps" value={value} options={options} onChange={onChange} />);
    return onChange;
  };

  it("shows the picked option on the trigger", () => {
    setup("a2");
    expect(screen.getByRole("combobox", { name: "App" }).textContent).toContain("stackin-frontend");
  });

  it("opens from the keyboard, filters by name and picks with Enter", () => {
    const onChange = setup();
    const trigger = screen.getByRole("combobox", { name: "App" });
    fireEvent.keyDown(trigger, { key: "ArrowDown" });

    const search = screen.getByRole("combobox", { name: "Search apps" });
    expect(document.activeElement).toBe(search);
    fireEvent.change(search, { target: { value: "front" } });
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["stackin-frontend"]);

    fireEvent.keyDown(search, { key: "Enter" });
    expect(onChange).toHaveBeenCalledWith("a2");
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });

  it("moves through the matches with the arrows and types spaces into the search", () => {
    const onChange = setup();
    fireEvent.click(screen.getByRole("combobox", { name: "App" }));
    const search = screen.getByRole("combobox", { name: "Search apps" });

    fireEvent.change(search, { target: { value: "stackin" } });
    fireEvent.keyDown(search, { key: " " });
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.keyDown(search, { key: "ArrowDown" });
    expect(search.getAttribute("aria-activedescendant")).toBe(screen.getAllByRole("option")[1].id);
    fireEvent.keyDown(search, { key: "Enter" });
    expect(onChange).toHaveBeenCalledWith("a2");
  });

  it("says when nothing matches and closes on Escape without picking", () => {
    const onChange = setup("a1");
    fireEvent.click(screen.getByRole("combobox", { name: "App" }));
    const search = screen.getByRole("combobox", { name: "Search apps" });

    fireEvent.change(search, { target: { value: "zzz" } });
    expect(screen.getByText("No match")).toBeTruthy();
    fireEvent.keyDown(search, { key: "Enter" });
    fireEvent.keyDown(search, { key: "Escape" });

    expect(onChange).not.toHaveBeenCalled();
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole("combobox", { name: "App" }));
  });

  it("hands focus back to the trigger when Tab leaves the search", () => {
    setup();
    const trigger = screen.getByRole("combobox", { name: "App" });
    fireEvent.click(trigger);
    fireEvent.keyDown(screen.getByRole("combobox", { name: "Search apps" }), { key: "Tab" });

    expect(screen.queryByRole("listbox")).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });
});
