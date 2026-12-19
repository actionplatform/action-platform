import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { KeyRound } from "lucide-react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { type AppServiceState, type ServiceDefinition } from "../model";
import { secretsService } from "../secrets/definition";
import { ServiceCatalogView } from "./service-catalog-view";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));

const BASE = "/projects/p1/apps/a1";
const queue: ServiceDefinition = { id: "queues", name: "Queues", description: "Send messages between apps.", category: "messaging", icon: KeyRound, route: "queues", availability: "coming-soon" };
const cache: ServiceDefinition = { id: "cache", name: "Cache", description: "Keep hot data close.", category: "databases", icon: KeyRound, route: "cache", availability: "available" };

const off: AppServiceState[] = [{ serviceId: "secrets", enabled: false }];
const on: AppServiceState[] = [{ serviceId: "secrets", enabled: true, summary: "18 secrets · 2 scopes", counts: { secrets: 18, scopes: 2 } }];

const settle = () => act(() => { vi.advanceTimersByTime(300); });

describe("ServiceCatalogView", () => {
  beforeEach(() => vi.useFakeTimers());

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
    window.history.replaceState(null, "", "/");
  });

  it("lists an enabled service as a clickable row with its summary", () => {
    render(<ServiceCatalogView services={[secretsService]} states={on} base={BASE} />);

    const row = screen.getByRole("link", { name: /Secrets/ });

    expect(row).toHaveAttribute("href", `${BASE}/services/secrets`);
    expect(within(row).getByText("Enabled")).toBeInTheDocument();
    expect(within(row).getByText("18 secrets · 2 scopes")).toBeInTheDocument();
    expect(within(row).getByText("Manage")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Enabled" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Available services" })).toBeNull();
  });

  it("lists a disabled service as an available card that leads to its setup", () => {
    render(<ServiceCatalogView services={[secretsService]} states={off} base={BASE} />);

    const card = screen.getByRole("link", { name: /Secrets/ });

    expect(card).toHaveAttribute("href", `${BASE}/services/secrets`);
    expect(within(card).getByText("Configure")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Available services" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Enabled" })).toBeNull();
  });

  it("shows no switch, table or form inside the catalog", () => {
    render(<ServiceCatalogView services={[secretsService]} states={on} base={BASE} />);

    expect(screen.queryByRole("switch")).toBeNull();
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.queryByRole("form")).toBeNull();
  });

  it("shows a coming-soon service with its badge and no action", () => {
    render(<ServiceCatalogView services={[secretsService, queue]} states={[...off, { serviceId: "queues", enabled: false }]} base={BASE} />);

    expect(screen.getByText("Coming soon")).toBeInTheDocument();
    expect(screen.getAllByRole("link")).toHaveLength(1);
  });

  it("filters by name and description after the search settles", () => {
    render(<ServiceCatalogView services={[secretsService, cache]} states={[...off, { serviceId: "cache", enabled: false }]} base={BASE} />);

    fireEvent.change(screen.getByRole("searchbox", { name: "Search services" }), { target: { value: "hot data" } });
    expect(screen.getByText("Secrets")).toBeInTheDocument();
    settle();

    expect(screen.queryByText("Secrets")).toBeNull();
    expect(screen.getByText("Cache")).toBeInTheDocument();
    expect(window.location.search).toBe("?q=hot+data");
  });

  it("says nothing matched and clears the filters", () => {
    render(<ServiceCatalogView services={[secretsService]} states={off} base={BASE} />);

    fireEvent.change(screen.getByRole("searchbox", { name: "Search services" }), { target: { value: "zzz" } });
    settle();

    expect(screen.getByText("No services found")).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: "Clear filters" })[0]);
    settle();

    expect(screen.getByText("Secrets")).toBeInTheDocument();
    expect(window.location.search).toBe("");
  });

  it("builds the category menu from the registered services only", () => {
    render(<ServiceCatalogView services={[secretsService, cache]} states={off} base={BASE} />);

    fireEvent.click(screen.getByRole("combobox", { name: "Filter by category" }));

    const labels = screen.getAllByRole("option").map((o) => o.textContent);

    expect(labels).toEqual(["All categories", "Security", "Databases"]);
  });

  it("filters by the chosen category", () => {
    render(<ServiceCatalogView services={[secretsService, cache]} states={[...off, { serviceId: "cache", enabled: false }]} base={BASE} />);

    fireEvent.click(screen.getByRole("combobox", { name: "Filter by category" }));
    fireEvent.click(screen.getByRole("option", { name: "Databases" }));
    settle();

    expect(screen.queryByText("Secrets")).toBeNull();
    expect(screen.getByText("Cache")).toBeInTheDocument();
    expect(window.location.search).toBe("?category=databases");
  });

  it("starts from the filters in the address", () => {
    render(<ServiceCatalogView services={[secretsService, cache]} states={off} base={BASE} initial={{ query: "cache", category: "" }} />);

    expect(screen.getByRole("searchbox", { name: "Search services" })).toHaveValue("cache");
    expect(screen.queryByText("Secrets")).toBeNull();
  });

  it("shows an empty state when the platform registers no service", () => {
    render(<ServiceCatalogView services={[]} states={[]} base={BASE} />);

    expect(screen.getByText("No services yet")).toBeInTheDocument();
    expect(screen.queryByRole("searchbox")).toBeNull();
  });

  it("refreshes from new states without a reload", () => {
    const { rerender } = render(<ServiceCatalogView services={[secretsService]} states={off} base={BASE} />);

    expect(screen.queryByRole("heading", { name: "Enabled" })).toBeNull();

    rerender(<ServiceCatalogView services={[secretsService]} states={on} base={BASE} />);

    expect(screen.getByRole("heading", { name: "Enabled" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Available services" })).toBeNull();
  });
});
