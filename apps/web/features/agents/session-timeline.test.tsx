import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { createRef } from "react";
import { afterEach, describe, expect, it } from "vitest";
import type { AgentEvent } from "@/lib/api/agents";
import { orderEvents, PAGE, SessionTimeline } from "./session-timeline";

const event = (id: string, extra: Partial<AgentEvent> = {}): AgentEvent => ({
  id,
  session_id: "s1",
  actor_id: null,
  kind: "note",
  title: `Event ${id}`,
  status: null,
  detail: null,
  url: null,
  created_at: "2026-01-01T00:00:00Z",
  ...extra,
});

afterEach(cleanup);

describe("orderEvents", () => {
  it("dedupes by id and orders chronologically keeping ties stable", () => {
    const out = orderEvents([
      event("b", { created_at: "2026-01-01T00:02:00Z" }),
      event("a", { created_at: "2026-01-01T00:01:00Z" }),
      event("c", { created_at: "2026-01-01T00:01:00Z" }),
      event("a", { created_at: "2026-01-01T00:01:00Z", title: "Updated" }),
    ]);

    expect(out.map((e) => e.id)).toEqual(["a", "c", "b"]);
    expect(out[0].title).toBe("Updated");
  });
});

describe("SessionTimeline", () => {
  it("renders one item per event without a connector after the last", () => {
    const { container } = render(<SessionTimeline events={[event("1"), event("2"), event("3")]} />);
    const items = within(screen.getByRole("list", { name: "Timeline" })).getAllByRole("listitem");

    expect(items).toHaveLength(3);
    expect(container.querySelectorAll("li > span.border-dotted")).toHaveLength(2);
  });

  it("labels milestones, reviews, decisions and blockers", () => {
    render(
      <SessionTimeline
        events={["milestone", "review", "decision", "blocker"].map((kind) => event(kind, { kind }))}
      />,
    );

    for (const label of ["Milestone", "Review", "Decision", "Blocker"]) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }
  });

  it("falls back for unknown kinds and expands long details inline", () => {
    const detail = "line\n".repeat(6);
    render(<SessionTimeline events={[event("1", { kind: "brand_new_kind", detail })]} />);

    expect(screen.getByText("brand new kind")).toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: "Show more" });

    expect(toggle).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(toggle);

    expect(screen.getByRole("button", { name: "Show less" })).toHaveAttribute("aria-expanded", "true");
  });

  it("shows Live only when asked and pages earlier activity", () => {
    const events = Array.from({ length: PAGE + 5 }, (_, i) => event(`e${i}`, { created_at: `2026-01-01T00:${String(i).padStart(2, "0")}:00Z` }));
    const { rerender } = render(<SessionTimeline events={events} />);

    expect(screen.queryByText("Live")).toBeNull();
    expect(screen.getAllByRole("listitem")).toHaveLength(PAGE);

    fireEvent.click(screen.getByRole("button", { name: "Show earlier activity (5)" }));

    expect(screen.getAllByRole("listitem")).toHaveLength(PAGE + 5);

    rerender(<SessionTimeline events={events} live />);

    expect(screen.getByText("Live")).toBeInTheDocument();
  });

  it("offers New activity when the reader is away from the bottom and follows otherwise", () => {
    const holder = document.createElement("div");
    const scroller = createRef<HTMLElement>() as { current: HTMLElement | null };
    scroller.current = holder;
    const scrolls: number[] = [];
    Object.defineProperty(holder, "scrollHeight", { value: 1000, configurable: true });
    Object.defineProperty(holder, "clientHeight", { value: 300, configurable: true });
    let top = 700;
    Object.defineProperty(holder, "scrollTop", {
      configurable: true,
      get: () => top,
      set: (value: number) => {
        top = value;
        scrolls.push(value);
      },
    });

    const { rerender } = render(<SessionTimeline events={[event("1")]} scroller={scroller} />);

    rerender(<SessionTimeline events={[event("1"), event("2")]} scroller={scroller} />);

    expect(scrolls).toEqual([1000]);
    expect(screen.queryByRole("button", { name: /New activity/ })).toBeNull();

    top = 100;
    act(() => {
      holder.dispatchEvent(new Event("scroll"));
    });
    rerender(<SessionTimeline events={[event("1"), event("2"), event("3")]} scroller={scroller} />);

    expect(screen.getByRole("button", { name: /New activity/ })).toBeInTheDocument();
    expect(scrolls).toEqual([1000]);

    fireEvent.click(screen.getByRole("button", { name: /New activity/ }));

    expect(scrolls).toEqual([1000, 1000]);
    expect(screen.queryByRole("button", { name: /New activity/ })).toBeNull();
  });
});
