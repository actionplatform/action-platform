import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { CalendarDay, CalendarMonth, FreezeRow } from "@/lib/v1";
import { CalendarView } from "./calendar-view";

vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }), usePathname: () => "/calendar", useSearchParams: () => new URLSearchParams() }));

const loadCalendar = vi.fn();
const switchFreeze = vi.fn();
const createFreeze = vi.fn();
vi.mock("./actions", () => ({
  loadCalendar: (...args: unknown[]) => loadCalendar(...args),
  switchFreeze: (...args: unknown[]) => switchFreeze(...args),
  createFreeze: (...args: unknown[]) => createFreeze(...args),
  setTimezone: vi.fn(),
}));

function day(date: string, over: Partial<CalendarDay> = {}): CalendarDay {
  return { date, in_month: date.startsWith("2026-11"), deploys: [], freezes: [], held: 0, ...over };
}

const weekend: FreezeRow = {
  id: "f1",
  name: "Weekend",
  starts_at: "2026-11-27T18:00:00",
  ends_at: "2026-11-30T08:00:00",
  repeat: "weekly",
  criticalities: ["critical", "high"],
  app_ids: [],
  project_id: null,
  enabled: true,
  can_edit: true,
  created_at: "2026-11-20T10:00:00Z",
  updated_at: "2026-11-20T10:00:00Z",
};

function month(over: Partial<CalendarMonth> = {}): CalendarMonth {
  return {
    month: "2026-11",
    timezone: "America/Sao_Paulo",
    today: "2026-11-30",
    apps: [{ id: "a1", name: "stackin-api", project_id: "p1" }, { id: "a2", name: "stackin-frontend", project_id: "p1" }],
    days: [
      day("2026-11-27", { freezes: [{ freeze_id: "f1", name: "Weekend", starts: "18:00", ends: null }] }),
      day("2026-11-28", {
        freezes: [{ freeze_id: "f1", name: "Weekend", starts: null, ends: null }],
        held: 2,
        deploys: [{ app_id: "a1", app: "stackin-api", project_id: "p1", count: 2, last_version: "0.69.1", last_at: "2026-11-28T12:00:00Z" }],
      }),
      day("2026-11-30"),
    ],
    freezes: [weekend],
    ...over,
  };
}

const pickApp = async (name: string) => {
  const trigger = screen.getByRole("combobox", { name: "App" }) as HTMLButtonElement;
  await waitFor(() => expect(trigger.disabled).toBe(false));
  fireEvent.click(trigger);
  fireEvent.click(screen.getByRole("option", { name }));
};

const fill = () => {
  fireEvent.change(screen.getByPlaceholderText("Weekend"), { target: { value: "Year-end" } });
  fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-12-21T00:00" } });
  fireEvent.change(screen.getByLabelText("To"), { target: { value: "2027-01-04T08:00" } });
};

const view = (over: Partial<Parameters<typeof CalendarView>[0]> = {}) =>
  render(<CalendarView initial={month()} canCreateOrganization manageableProjects={[{ id: "p1", name: "Web" }]} projects={[{ id: "p1", name: "Web" }]} {...over} />);

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("CalendarView", () => {
  it("draws freeze bands, deploy bars and marks a day with deploys inside a freeze", () => {
    view();

    expect(screen.getByText("November 2026")).toBeTruthy();
    expect(screen.getAllByText("Weekend · from 18:00").length).toBe(1);
    const held = screen.getByRole("button", { name: /Saturday, 28 November: 2 production deploys, Weekend all day, 2 inside a freeze/ });
    expect(within(held).getByText("2")).toBeTruthy();
  });

  it("shows the picked day's freezes, the held warning and the deploys per app", () => {
    view();
    fireEvent.click(screen.getByRole("button", { name: /Saturday, 28 November/ }));

    expect(screen.getByRole("heading", { name: "Saturday, 28 November" })).toBeTruthy();
    expect(screen.getByText(/^2 of 2 production deploys/)).toBeTruthy();
    expect(screen.getByText("0.69.1")).toBeTruthy();
  });

  it("opens on today with no production deploy", () => {
    view();

    expect(screen.getByRole("heading", { name: "Monday, 30 November" })).toBeTruthy();
    expect(screen.getByText("No production deploy.")).toBeTruthy();
  });

  it("loads another month and filters by app through the API", async () => {
    loadCalendar.mockResolvedValue({ ok: true, data: month({ month: "2026-12", days: [day("2026-12-01")] }) });
    view();

    fireEvent.click(screen.getByRole("button", { name: "Next month" }));
    await waitFor(() => expect(screen.getByText("December 2026")).toBeTruthy());
    expect(loadCalendar).toHaveBeenLastCalledWith("2026-12", null);

    await pickApp("stackin-frontend");
    await waitFor(() => expect(loadCalendar).toHaveBeenLastCalledWith("2026-12", "a2"));
  });

  it("filters by one app from a searchable selector and goes back to every app", async () => {
    loadCalendar.mockResolvedValue({ ok: true, data: month() });
    view();
    fireEvent.click(screen.getByRole("button", { name: /Saturday, 28 November/ }));
    expect(screen.getByRole("combobox", { name: "App" }).textContent).toContain("All apps");

    fireEvent.click(screen.getByRole("combobox", { name: "App" }));
    fireEvent.change(screen.getByRole("combobox", { name: "Search apps" }), { target: { value: "API" } });
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["stackin-api"]);
    fireEvent.keyDown(screen.getByRole("combobox", { name: "Search apps" }), { key: "Enter" });

    expect(document.activeElement).toBe(screen.getByRole("combobox", { name: "App" }));
    expect((screen.getByRole("combobox", { name: "App" }) as HTMLButtonElement).disabled).toBe(false);
    await waitFor(() => expect(screen.getByRole("combobox", { name: "App" }).textContent).toContain("stackin-api"));
    expect(loadCalendar).toHaveBeenLastCalledWith("2026-11", "a1");
    expect(screen.getByRole("heading", { name: "Saturday, 28 November" })).toBeTruthy();

    await pickApp("All apps");
    await waitFor(() => expect(screen.getByRole("combobox", { name: "App" }).textContent).toContain("All apps"));
    expect(loadCalendar).toHaveBeenLastCalledWith("2026-11", null);
  });

  it("switches a freeze off and draws the month again", async () => {
    switchFreeze.mockResolvedValue({ ok: true, data: { ...weekend, enabled: false } });
    loadCalendar.mockResolvedValue({ ok: true, data: month({ freezes: [{ ...weekend, enabled: false }] }) });
    view();

    const toggle = screen.getByRole("switch", { name: "Freeze Weekend on" });
    expect(toggle.getAttribute("aria-checked")).toBe("true");
    fireEvent.click(toggle);

    await waitFor(() => expect(screen.getByRole("switch", { name: "Freeze Weekend on" }).getAttribute("aria-checked")).toBe("false"));
    expect(switchFreeze).toHaveBeenCalledWith("f1", false);
  });

  it("leaves the switch to whoever may edit the freeze", () => {
    view({ initial: month({ freezes: [{ ...weekend, can_edit: false }] }), canCreateOrganization: false, manageableProjects: [] });

    expect((screen.getByRole("switch", { name: "Freeze Weekend on" }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.queryByRole("button", { name: "New freeze" })).toBeNull();
  });

  it("creates a freeze on the page, not in a dialog", async () => {
    createFreeze.mockResolvedValue({ ok: true, data: weekend });
    loadCalendar.mockResolvedValue({ ok: true, data: month() });
    view();

    fireEvent.click(screen.getByRole("button", { name: "New freeze" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    fill();
    fireEvent.click(within(screen.getByRole("group", { name: /^Apps/ })).getByRole("button", { name: "stackin-api" }));
    fireEvent.click(screen.getByRole("button", { name: "Create freeze" }));

    await waitFor(() => expect(createFreeze).toHaveBeenCalled());
    expect(createFreeze.mock.calls[0][0]).toEqual({
      name: "Year-end",
      starts_at: "2026-12-21T00:00",
      ends_at: "2027-01-04T08:00",
      repeat: "none",
      criticalities: ["high", "critical"],
      app_ids: ["a1"],
      project_id: null,
      enabled: true,
    });
    await waitFor(() => expect(screen.queryByRole("button", { name: "Create freeze" })).toBeNull());
    expect(screen.getByRole("heading", { name: "Monday, 30 November" })).toBeTruthy();
  });

  it("puts the form in place of the day details and goes back to them on cancel", () => {
    view();
    fireEvent.click(screen.getByRole("button", { name: /Saturday, 28 November/ }));
    fireEvent.click(screen.getByRole("button", { name: "New freeze" }));

    expect(screen.queryByRole("heading", { name: "Saturday, 28 November" })).toBeNull();
    expect(screen.getByRole("heading", { name: /New freeze/ })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Freezes" })).toBeTruthy();
    expect(document.activeElement).toBe(screen.getByPlaceholderText("Weekend"));
    expect(screen.getByRole("button", { name: /Saturday, 28 November/ }).getAttribute("aria-pressed")).toBe("true");

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(screen.queryByRole("heading", { name: /New freeze/ })).toBeNull();
    expect(screen.getByRole("heading", { name: "Saturday, 28 November" })).toBeTruthy();
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "New freeze" }));
  });

  it("keeps what was typed when the API refuses the freeze", async () => {
    createFreeze.mockResolvedValue({ ok: false, error: "A freeze with this name exists." });
    view();
    fireEvent.click(screen.getByRole("button", { name: "New freeze" }));
    fill();
    fireEvent.click(screen.getByRole("button", { name: "Create freeze" }));

    await waitFor(() => expect(screen.getByRole("alert").textContent).toBe("A freeze with this name exists."));
    expect((screen.getByPlaceholderText("Weekend") as HTMLInputElement).value).toBe("Year-end");
    expect((screen.getByLabelText("From") as HTMLInputElement).value).toBe("2026-12-21T00:00");
    expect((screen.getByLabelText("To") as HTMLInputElement).value).toBe("2027-01-04T08:00");
    expect(loadCalendar).not.toHaveBeenCalled();
  });

  it("says what is wrong with a draft before sending it", () => {
    view();

    fireEvent.click(screen.getByRole("button", { name: "New freeze" }));
    fireEvent.click(screen.getByRole("button", { name: "Create freeze" }));

    expect(screen.getByRole("alert").textContent).toMatch(/Name the freeze/);
    expect(createFreeze).not.toHaveBeenCalled();
  });
});
