import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PluginSection } from "./plugin-section";

const cards = vi.hoisted(() => ({ plugins: [] as { slug: string; name: string }[] }));

vi.mock("@/lib/plugin-cards", () => ({ pluginCards: async () => ({ plugins: cards.plugins, canManage: true, organization: "acme", issuerHost: "ap.example.com" }) }));
vi.mock("@/features/plugins", () => ({ PluginCards: ({ plugins }: { plugins: { name: string }[] }) => <ul>{plugins.map((p) => <li key={p.name}>{p.name}</li>)}</ul> }));

describe("PluginSection", () => {
  afterEach(cleanup);

  it("renders nothing when no plugin matches and no empty text is given", async () => {
    cards.plugins = [];
    expect(await PluginSection({ groups: ["access", "other"], title: "Other plugins", description: "d" })).toBeNull();
  });

  it("shows the empty text when one is given", async () => {
    cards.plugins = [];
    render(await PluginSection({ groups: ["deploy"], title: "Targets", description: "d", empty: "No deploy plugin is installed." }));
    expect(screen.getByText("No deploy plugin is installed.")).toBeInTheDocument();
  });

  it("lists the plugins of its groups", async () => {
    cards.plugins = [{ slug: "example", name: "Example" }];
    render(await PluginSection({ groups: ["access", "other"], title: "Other plugins", description: "d" }));
    expect(screen.getByText("Other plugins")).toBeInTheDocument();
    expect(screen.getByText("Example")).toBeInTheDocument();
  });
});
