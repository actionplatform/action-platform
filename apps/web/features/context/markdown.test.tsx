import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { Markdown } from "./markdown";

afterEach(cleanup);

describe("Markdown", () => {
  it("renders headings, lists, emphasis and inline code", () => {
    render(<Markdown source={"# Title\n\nSome **bold** and *soft* and `code`.\n\n- one\n- two\n\n1. first\n2. second"} />);

    expect(screen.getByRole("heading", { level: 1, name: "Title" })).toBeInTheDocument();
    expect(screen.getByText("bold").tagName).toBe("STRONG");
    expect(screen.getByText("soft").tagName).toBe("EM");
    expect(screen.getByText("code").tagName).toBe("CODE");
    expect(screen.getAllByRole("listitem")).toHaveLength(4);
  });

  it("keeps fenced code verbatim", () => {
    const { container } = render(<Markdown source={"```\n<b>x</b>\n# not a heading\n```"} />);

    expect(container.querySelector("pre code")?.textContent).toBe("<b>x</b>\n# not a heading");
    expect(screen.queryByRole("heading")).toBeNull();
  });

  it("escapes raw HTML", () => {
    const { container } = render(<Markdown source={'<script>alert(1)</script> <img src=x onerror="alert(1)">'} />);

    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
    expect(container).toHaveTextContent('<script>alert(1)</script> <img src=x onerror="alert(1)">');
  });

  it("links only http and https addresses", () => {
    render(<Markdown source={"[ok](https://example.com/a) and [bad](javascript:alert(1)) and [data](data:text/html,x)"} />);

    expect(screen.getByRole("link", { name: "ok" })).toHaveAttribute("href", "https://example.com/a");
    expect(screen.getAllByRole("link")).toHaveLength(1);
    expect(screen.getByText(/\[bad\]\(javascript:alert\(1\)\)/)).toBeInTheDocument();
  });

  it("renders a blockquote and a rule", () => {
    const { container } = render(<Markdown source={"> quoted\n\n---\n\nafter"} />);

    expect(container.querySelector("blockquote")).toHaveTextContent("quoted");
    expect(container.querySelector("hr")).not.toBeNull();
  });

  it("keeps underscores inside words and spaced asterisks", () => {
    const { container } = render(<Markdown source={"snake_case_name and 2 * 3 * 4 but _this_ is em"} />);

    expect(container).toHaveTextContent("snake_case_name and 2 * 3 * 4 but this is em");
    expect(container.querySelectorAll("em")).toHaveLength(1);
  });
});
