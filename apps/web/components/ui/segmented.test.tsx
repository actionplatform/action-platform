import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { SegmentedControl, type Segment } from "./segmented";

const options: Segment<"a" | "b" | "c">[] = [{ id: "a", label: "Alpha" }, { id: "b", label: "Beta", disabled: true }, { id: "c", label: "Gamma" }];

function Harness({ start = "a" as "a" | "b" | "c" }) {
  const [value, setValue] = useState(start);

  return <SegmentedControl label="Letters" value={value} onChange={setValue} options={options} />;
}

afterEach(cleanup);

describe("SegmentedControl", () => {
  it("is one tab stop on the selected option", () => {
    render(<Harness />);
    expect(screen.getByRole("radio", { name: "Alpha" })).toHaveAttribute("tabindex", "0");
    expect(screen.getByRole("radio", { name: "Gamma" })).toHaveAttribute("tabindex", "-1");
  });

  it("moves the selection and the focus with the arrow keys, skipping disabled options", () => {
    render(<Harness />);
    const alpha = screen.getByRole("radio", { name: "Alpha" });
    alpha.focus();
    fireEvent.keyDown(alpha, { key: "ArrowRight" });
    expect(screen.getByRole("radio", { name: "Gamma" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("radio", { name: "Gamma" })).toHaveFocus();
    fireEvent.keyDown(screen.getByRole("radio", { name: "Gamma" }), { key: "ArrowRight" });
    expect(screen.getByRole("radio", { name: "Alpha" })).toHaveAttribute("aria-checked", "true");
    fireEvent.keyDown(screen.getByRole("radio", { name: "Alpha" }), { key: "ArrowUp" });
    expect(screen.getByRole("radio", { name: "Gamma" })).toHaveAttribute("aria-checked", "true");
  });

  it("ignores other keys", () => {
    render(<Harness />);
    fireEvent.keyDown(screen.getByRole("radio", { name: "Alpha" }), { key: "Enter" });
    expect(screen.getByRole("radio", { name: "Alpha" })).toHaveAttribute("aria-checked", "true");
  });
});
