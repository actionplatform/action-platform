import { describe, expect, it } from "vitest";
import type { Matrix } from "./api";
import { typeIcon, typesIn } from "./catalog";

const matrix = {
  types: [
    { id: "web", label: "Web application", description: "APIs", scope_kind: "web" },
    { id: "static", label: "Static site", description: "Built files", scope_kind: "static" },
    { id: "cli", label: "Command-line tool", description: "Binaries", scope_kind: "library" },
  ],
  stacks: [],
  projects: [
    { source: "official", type: "static", stack: "node", template: "astro", description: "", default: true, plain: false },
    { source: "official", type: "cli", stack: "go", template: "cobra", description: "", default: true, plain: false },
    { source: "official", type: "desktop", stack: "rust", template: "tauri", description: "", default: true, plain: false },
  ],
  clouds: [],
} as unknown as Matrix;

describe("typesIn", () => {
  it("lists the types templates use, with the index's description", () => {
    const types = typesIn(matrix);
    expect(types.map((t) => t.id)).toEqual(["static", "cli", "desktop"]);
    expect(types[0]).toMatchObject({ label: "Static site", description: "Built files" });
    expect(types[2]).toMatchObject({ label: "desktop", description: "" });
  });

  it("gives every new type its own icon", () => {
    const fallback = typeIcon("unknown");
    for (const id of ["static", "worker", "cli", "mobile", "desktop"]) expect(typeIcon(id)).not.toBe(fallback);
  });
});
