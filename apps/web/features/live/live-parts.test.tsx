import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const router = vi.hoisted(() => ({ replace: vi.fn(), refresh: vi.fn() }));

vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/live/tasks", useSearchParams: () => new URLSearchParams("status=done&task=t1") }));

import { LiveBadge, LiveError, ProjectPicker } from "./live-parts";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("LiveBadge", () => {
  it("says Live only while the stream is connected", () => {
    render(<LiveBadge status="live" />);
    expect(screen.getByText("Live")).toBeInTheDocument();
  });

  it("says Reconnecting while it is lost or polling and nothing while it connects", () => {
    const { rerender, container } = render(<LiveBadge status="reconnecting" />);
    expect(screen.getByText("Reconnecting")).toBeInTheDocument();
    rerender(<LiveBadge status="polling" />);
    expect(screen.getByText("Reconnecting")).toBeInTheDocument();
    rerender(<LiveBadge status="connecting" />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("ProjectPicker", () => {
  it("puts the chosen project in the URL and drops the open task", () => {
    render(<ProjectPicker projects={[{ id: "p1", name: "acme/storefront" }]} project={null} />);
    fireEvent.click(screen.getByRole("combobox", { name: "Project" }));
    fireEvent.click(screen.getByRole("option", { name: "acme/storefront" }));
    expect(router.replace).toHaveBeenCalledWith("/live/tasks?status=done&project=p1");
  });

  it("renders nothing without projects", () => {
    const { container } = render(<ProjectPicker projects={[]} project={null} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("LiveError", () => {
  it("shows the reason and retries", () => {
    render(<LiveError reason="The platform took too long to answer." />);
    expect(screen.getByRole("alert")).toHaveTextContent("The platform took too long to answer.");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  });
});
