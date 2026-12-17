import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ContextEntries } from "@/lib/api/context";

const actions = vi.hoisted(() => ({ createEntry: vi.fn(), changeEntry: vi.fn(), deleteEntry: vi.fn() }));
const nav = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("./actions", () => actions);
const search = vi.hoisted(() => ({ value: "" }));
vi.mock("next/navigation", () => ({ useRouter: () => nav, usePathname: () => "/projects/p1/apps/a1/context", useSearchParams: () => new URLSearchParams(search.value) }));

import { ContextPanel } from "./context-panel";

const item = (id: string, title: string, body: string, tags: string[]) => ({ id, project_id: null, app_id: "a1", title, body, tags, state: "saved", created_by: "u1", updated_by: "u1", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-02T00:00:00Z" });

const base: ContextEntries = {
  items: [item("e1", "Runbook", "Restart with **care**", ["ops", "db"]), item("e2", "Glossary", "- term", [])],
  can_write: true,
  can_delete: true,
};

function panel(entries: ContextEntries = base, q = "", tag = "", appId: string | null = "a1") {
  render(<ContextPanel projectId="p1" appId={appId} entries={entries} q={q} tag={tag} />);
}

beforeEach(() => {
  search.value = "";
  vi.clearAllMocks();
});

afterEach(cleanup);

describe("ContextPanel", () => {
  it("lists the entries with their tags and rendered body", () => {
    panel();

    expect(screen.getByText("Runbook")).toBeInTheDocument();
    expect(screen.getByText("Glossary")).toBeInTheDocument();
    expect(screen.getByText("care").tagName).toBe("STRONG");
    expect(screen.getByRole("button", { name: "ops" })).toBeInTheDocument();
  });

  it("searches by pushing the query to the address", () => {
    panel();

    fireEvent.change(screen.getByLabelText("Search context"), { target: { value: " restart " } });
    fireEvent.submit(screen.getByRole("search"));

    expect(nav.push).toHaveBeenCalledWith("/projects/p1/apps/a1/context?q=restart");
  });

  it("filters by tag and keeps the search", () => {
    panel(base, "restart");

    fireEvent.click(screen.getByRole("button", { name: "db" }));

    expect(nav.push).toHaveBeenCalledWith("/projects/p1/apps/a1/context?q=restart&tag=db");
  });

  it("clears an active tag filter", () => {
    panel(base, "", "ops");

    fireEvent.click(screen.getByRole("button", { name: "ops" }));

    expect(nav.push).toHaveBeenCalledWith("/projects/p1/apps/a1/context");
  });

  it("explains an empty list and an empty search", () => {
    panel({ items: [], can_write: true, can_delete: true });
    expect(screen.getByText("No context entries yet")).toBeInTheDocument();
    cleanup();

    panel({ items: [], can_write: true, can_delete: true }, "zzz");
    expect(screen.getByText("No entries match")).toBeInTheDocument();
  });

  it("hides create and edit without write access", () => {
    panel({ ...base, can_write: false });

    expect(screen.queryByRole("button", { name: /New entry/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Edit/ })).toBeNull();
    expect(screen.getAllByRole("button", { name: /^Delete/ })).toHaveLength(2);
  });

  it("hides delete without delete access", () => {
    panel({ ...base, can_delete: false });

    expect(screen.queryByRole("button", { name: /^Delete/ })).toBeNull();
    expect(screen.getByRole("button", { name: /New entry/ })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /^Edit/ })).toHaveLength(2);
  });

  it("shows no controls to a reader", () => {
    panel({ ...base, can_write: false, can_delete: false });

    expect(screen.queryByRole("button", { name: /New entry|^Edit|^Delete/ })).toBeNull();
  });

  it("asks before deleting and deletes the chosen entry", async () => {
    actions.deleteEntry.mockResolvedValue({ ok: true, data: null });
    panel();

    fireEvent.click(screen.getByRole("button", { name: "Delete Runbook" }));

    expect(screen.getByText("Delete Runbook?")).toBeInTheDocument();
    expect(actions.deleteEntry).not.toHaveBeenCalled();

    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Delete entry" })); });

    expect(actions.deleteEntry).toHaveBeenCalledWith("p1", "a1", "e1");
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("keeps the dialog and shows the reason when the delete fails", async () => {
    actions.deleteEntry.mockResolvedValue({ ok: false, error: "maintainer or higher" });
    panel();

    fireEvent.click(screen.getByRole("button", { name: "Delete Runbook" }));
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Delete entry" })); });

    expect(screen.getByRole("alert")).toHaveTextContent("maintainer or higher");
    expect(nav.refresh).not.toHaveBeenCalled();
  });

  it("creates an entry on the project when there is no app", async () => {
    actions.createEntry.mockResolvedValue({ ok: true, data: item("e3", "T", "b", ["a-b"]) });
    panel(base, "", "", null);

    fireEvent.click(screen.getByRole("button", { name: /New entry/ }));
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "  Deploy notes " } });
    fireEvent.change(screen.getByLabelText(/^Tags/), { target: { value: "Ops, a-b ops" } });
    fireEvent.change(screen.getByLabelText("Body"), { target: { value: "hello" } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Create entry" })); });

    expect(actions.createEntry).toHaveBeenCalledWith("p1", null, { title: "Deploy notes", body: "hello", tags: ["ops", "a-b"] });
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("edits an entry with its current values", async () => {
    actions.changeEntry.mockResolvedValue({ ok: true, data: base.items[0] });
    panel();

    fireEvent.click(screen.getByRole("button", { name: "Edit Runbook" }));

    expect(screen.getByLabelText("Title")).toHaveValue("Runbook");
    expect(screen.getByLabelText(/^Tags/)).toHaveValue("ops, db");

    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Runbook v2" } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Save entry" })); });

    expect(actions.changeEntry).toHaveBeenCalledWith("p1", "a1", "e1", { title: "Runbook v2", body: "Restart with **care**", tags: ["ops", "db"] });
  });

  it("shows the platform error and keeps the editor open", async () => {
    actions.createEntry.mockResolvedValue({ ok: false, error: "the body is over 8 KB" });
    panel();

    fireEvent.click(screen.getByRole("button", { name: /New entry/ }));
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "T" } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Create entry" })); });

    expect(screen.getByRole("alert")).toHaveTextContent("the body is over 8 KB");
    expect(nav.refresh).not.toHaveBeenCalled();
  });

  it("blocks saving without a title or over the size limit", () => {
    panel();

    fireEvent.click(screen.getByRole("button", { name: /New entry/ }));
    expect(screen.getByRole("button", { name: "Create entry" })).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "T" } });
    expect(screen.getByRole("button", { name: "Create entry" })).toBeEnabled();

    fireEvent.change(screen.getByLabelText("Body"), { target: { value: "é".repeat(4097) } });
    expect(screen.getByRole("button", { name: "Create entry" })).toBeDisabled();
    expect(screen.getByText("8194 / 8192 bytes")).toBeInTheDocument();
  });

  it("previews the body as escaped Markdown", () => {
    panel();

    fireEvent.click(screen.getByRole("button", { name: /New entry/ }));
    fireEvent.change(screen.getByLabelText("Body"), { target: { value: "# Hi\n\n<img src=x onerror=alert(1)> **ok**" } });
    fireEvent.click(screen.getByRole("button", { name: "Preview" }));

    const preview = screen.getByLabelText("Preview");

    expect(within(preview).getByRole("heading", { name: "Hi" })).toBeInTheDocument();
    expect(preview.querySelector("img")).toBeNull();
    expect(preview).toHaveTextContent("<img src=x onerror=alert(1)>");
    expect(within(preview).getByText("ok").tagName).toBe("STRONG");

    fireEvent.click(screen.getByRole("button", { name: "Write" }));

    expect(screen.getByLabelText("Body")).toHaveValue("# Hi\n\n<img src=x onerror=alert(1)> **ok**");
  });
});

describe("ContextPanel paging", () => {
  const long: ContextEntries = { ...base, items: Array.from({ length: 23 }, (_, i) => item(`e${i + 1}`, `Entry ${i + 1}`, "body", ["ops"])) };

  it("shows ten entries a page", () => {
    panel(long);

    expect(screen.getByText("Entry 10")).toBeInTheDocument();
    expect(screen.queryByText("Entry 11")).toBeNull();
    expect(screen.getByText("1–10 of 23 entries")).toBeInTheDocument();
  });

  it("opens the page in the URL and clamps one past the end", () => {
    search.value = "entries_page=99";
    panel(long);

    expect(screen.getByText("Entry 23")).toBeInTheDocument();
    expect(screen.getByText("21–23 of 23 entries")).toBeInTheDocument();
  });

  it("drops the page when a tag filter is picked", () => {
    search.value = "entries_page=2";
    panel(long);
    fireEvent.click(screen.getByRole("button", { name: "ops" }));

    expect(nav.push).toHaveBeenCalledWith("/projects/p1/apps/a1/context?tag=ops");
  });
});
