import { describe, expect, it } from "vitest";
import type { HubItemRow } from "@/lib/api/hub";
import { actionLabel, bandOf, countByKind, filterItems, isExportOnly, listTitle, parseReport, scopesOf, slugOf, sortItems, targetsOf, versionLabel } from "./hub-item";

function item(over: Partial<HubItemRow>): HubItemRow {
  return { id: "i", kind: "skill", scope: "organization", slug: "s", name: "Skill", description: "", tags: [], project_id: null, app_id: null, created_by: null, created_at: "2026-01-01T00:00:00Z", latest: "1.0.0", quality_score: 80, targets: [], ...over };
}

const items = [
  item({ id: "a", name: "Alpha", kind: "skill", quality_score: 95, targets: ["claude", "codex"], tags: ["review"] }),
  item({ id: "b", name: "Beta", kind: "plugin", scope: "project", quality_score: 72, targets: ["claude"] }),
  item({ id: "c", name: "Gamma", kind: "asset", scope: "app", quality_score: null, targets: ["chatgpt"], description: "Logo pack" }),
  item({ id: "d", name: "Delta", kind: "skill", quality_score: 88 }),
];

const all = { kind: "all", q: "", scope: "all", target: "all" } as const;

describe("bandOf", () => {
  it("maps 90 and above to excellent", () => {
    expect(bandOf(90)).toBe("excellent");
    expect(bandOf(100)).toBe("excellent");
  });

  it("maps 70 to 89 to good", () => {
    expect(bandOf(89)).toBe("good");
    expect(bandOf(70)).toBe("good");
  });

  it("maps below 70 to low and no score to none", () => {
    expect(bandOf(69)).toBe("low");
    expect(bandOf(null)).toBeNull();
    expect(bandOf(undefined)).toBeNull();
  });
});

describe("filterItems", () => {
  it("filters by kind", () => {
    expect(filterItems(items, { ...all, kind: "skill" }).map((i) => i.id)).toEqual(["a", "d"]);
    expect(filterItems(items, { ...all, kind: "plugin" }).map((i) => i.id)).toEqual(["b"]);
    expect(filterItems(items, all)).toHaveLength(4);
  });

  it("filters by scope and target", () => {
    expect(filterItems(items, { ...all, scope: "project" }).map((i) => i.id)).toEqual(["b"]);
    expect(filterItems(items, { ...all, target: "claude" }).map((i) => i.id)).toEqual(["a", "b"]);
  });

  it("searches name, description and tags", () => {
    expect(filterItems(items, { ...all, q: "logo" }).map((i) => i.id)).toEqual(["c"]);
    expect(filterItems(items, { ...all, q: "REVIEW" }).map((i) => i.id)).toEqual(["a"]);
  });
});

describe("sortItems", () => {
  it("sorts by score, unscored last when descending", () => {
    expect(sortItems(items, "score-desc").map((i) => i.id)).toEqual(["a", "d", "b", "c"]);
    expect(sortItems(items, "score-asc").map((i) => i.id)).toEqual(["c", "b", "d", "a"]);
  });

  it("sorts by name", () => {
    expect(sortItems(items, "name").map((i) => i.name)).toEqual(["Alpha", "Beta", "Delta", "Gamma"]);
  });
});

describe("catalog facets", () => {
  it("counts per kind", () => {
    expect(countByKind(items)).toEqual({ all: 4, skill: 2, plugin: 1, asset: 1 });
  });

  it("lists the targets and scopes that exist", () => {
    expect(targetsOf(items)).toEqual(["chatgpt", "claude", "codex"]);
    expect(scopesOf(items)).toEqual(["organization", "project", "app"]);
  });

  it("titles the list by kind", () => {
    expect(listTitle("all")).toBe("All packages");
    expect(listTitle("plugin")).toBe("Plugins");
  });
});

describe("actions", () => {
  it("exports for export-only targets and installs otherwise", () => {
    expect(isExportOnly(["chatgpt"])).toBe(true);
    expect(actionLabel(["chatgpt"])).toBe("Export");
    expect(actionLabel(["claude", "chatgpt"])).toBe("Install");
    expect(actionLabel([])).toBe("Install");
  });
});

describe("labels", () => {
  it("prefixes the version once", () => {
    expect(versionLabel("1.2.0")).toBe("v1.2.0");
    expect(versionLabel("v1.2.0")).toBe("v1.2.0");
    expect(versionLabel(null)).toBe("no version");
  });

  it("slugs a name", () => {
    expect(slugOf(" My Cool_Skill! ")).toBe("my-cool-skill");
  });
});

describe("parseReport", () => {
  it("reads the findings of a lint report", () => {
    const report = parseReport({ score: 82, band: "good", minimum: 70, accepted: true, findings: [{ rule: "desc", severity: "soft", weight: 5, message: "short", fix: "expand" }], hard_failures: [] });
    expect(report?.score).toBe(82);
    expect(report?.findings[0]).toMatchObject({ rule: "desc", severity: "soft", weight: 5, fix: "expand", detail: "" });
  });

  it("returns null when there is no score", () => {
    expect(parseReport({})).toBeNull();
    expect(parseReport(null)).toBeNull();
  });
});
