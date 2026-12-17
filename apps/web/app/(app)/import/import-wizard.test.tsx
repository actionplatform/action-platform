import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ search: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace, push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/import",
  useSearchParams: () => new URLSearchParams(nav.search),
}));

const loadOrganizations = vi.hoisted(() => vi.fn());
const loadPreview = vi.hoisted(() => vi.fn());
vi.mock("./actions", () => ({ loadOrganizations, loadPreview, startImport: vi.fn(), importJob: vi.fn() }));

import { ImportWizard } from "./import-wizard";

const repositories = Array.from({ length: 12 }, (_, i) => ({ name: `repo-${i + 1}`, full_name: `acme/repo-${i + 1}`, description: null, private: false, archived: false, fork: false, language: null, imported_as: null }));
const people = Array.from({ length: 11 }, (_, i) => ({ login: `user${i + 1}`, name: `User ${i + 1}`, email: null, role: "member", status: "user" }));
const preview = { limits: [], problems: [], projects: [], repositories, teams: [], people };

function wizard() {
  return render(<ImportWizard hosts={[{ id: "h1", kind: "github", name: "GitHub", login: "ana" }]} roles={[{ id: "developer", label: "Developer" }]} projects={[]} canManage />);
}

async function pickOrganization() {
  fireEvent.click(await screen.findByRole("combobox", { name: /Organization/ }));
  fireEvent.click(await screen.findByRole("option", { name: /acme/ }));
}

beforeEach(() => {
  nav.search = "";
  nav.replace.mockReset();
  loadOrganizations.mockResolvedValue({ ok: true, data: { organizations: [{ login: "acme", name: "acme", kind: "org" }], install_url: null } });
  loadPreview.mockResolvedValue({ ok: true, data: preview });
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(cleanup);

describe("Import preview paging", () => {
  it("pages repositories and people on their own keys", async () => {
    nav.search = "repos_page=2";
    wizard();
    await waitFor(() => expect((screen.getByRole("combobox", { name: /Organization/ }) as HTMLButtonElement).disabled).toBe(false));
    await pickOrganization();
    expect(await screen.findByText("11–12 of 12 repositories")).toBeInTheDocument();
    expect(screen.getByText("1–10 of 11 people")).toBeInTheDocument();
  });

  it("clamps a page past the end", async () => {
    nav.search = "people_page=9";
    wizard();
    await waitFor(() => expect((screen.getByRole("combobox", { name: /Organization/ }) as HTMLButtonElement).disabled).toBe(false));
    await pickOrganization();
    expect(await screen.findByText("11–11 of 11 people")).toBeInTheDocument();
  });

  it("writes the next repositories page to the URL", async () => {
    wizard();
    await waitFor(() => expect((screen.getByRole("combobox", { name: /Organization/ }) as HTMLButtonElement).disabled).toBe(false));
    await pickOrganization();
    await screen.findByText("1–10 of 12 repositories");
    fireEvent.click(screen.getAllByRole("button", { name: "Next page" })[0]);
    expect(nav.replace).toHaveBeenCalledWith("/import?repos_page=2", { scroll: false });
  });
});
