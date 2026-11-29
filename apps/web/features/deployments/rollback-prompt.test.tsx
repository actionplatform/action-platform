import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { DeploymentsRow } from "@/lib/v1";

const mocks = vi.hoisted(() => ({ rollbackPrompt: vi.fn() }));
vi.mock("./actions", () => ({ rollbackPrompt: mocks.rollbackPrompt }));

import { RollbackPrompts } from "./rollback-prompt";
import { rollbackPairs } from "./targets";

afterEach(cleanup);

const row = (target: string, stage: string | null, version: string, status: string) => ({ id: `${target}-${stage}-${version}`, target, kind: "aws/lambda", stage, version, status, executor: "platform", synced_at: "2026-11-01T10:00:00Z" });

const found = {
  targets: [
    { name: "lambda", kind: "aws/lambda", run_by: "platform", stages: ["dev", "prod"] },
    { name: "pypi", kind: "pypi", run_by: "github_actions", stages: [] },
  ],
  deployments: [
    row("pypi", null, "1.4.0", "verified"),
    row("lambda", "prod", "1.5.0", "failure"),
    row("lambda", "prod", "1.4.0", "verified"),
    row("lambda", "dev", "1.5.0", "success"),
    row("lambda", "prod", "1.3.0", "verified"),
    row("lambda", "staging", "1.2.0", "running"),
  ],
} as unknown as DeploymentsRow;

describe("rollbackPairs", () => {
  it("keeps one pair per target and scope, at the newest release that shipped, in target order", () => {
    expect(rollbackPairs(found)).toEqual([
      { target: "lambda", stage: "dev", version: "1.5.0" },
      { target: "lambda", stage: "prod", version: "1.4.0" },
      { target: "pypi", stage: null, version: "1.4.0" },
    ]);
    expect(rollbackPairs(null)).toEqual([]);
  });
});

describe("RollbackPrompts", () => {
  beforeEach(() => {
    mocks.rollbackPrompt.mockReset();
    mocks.rollbackPrompt.mockResolvedValue({ ok: true, data: "# Roll back `lambda` in `prod` of demo\n\n## Goal\n" });
  });

  it("renders nothing without a target that shipped", () => {
    const { container } = render(<RollbackPrompts projectId="p1" appId="a1" pairs={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("previews the rollback prompt of one target and scope", async () => {
    render(<RollbackPrompts projectId="p1" appId="a1" pairs={rollbackPairs(found)} />);
    const items = within(screen.getByRole("list", { name: "Rollback targets" })).getAllByRole("listitem");
    expect(items).toHaveLength(3);
    fireEvent.click(within(items[1]).getByRole("button", { name: "Copy prompt" }));
    const preview = await screen.findByLabelText("Prompt preview");
    expect(preview).toHaveTextContent("## Goal");
    expect(mocks.rollbackPrompt).toHaveBeenCalledWith("p1", "a1", "lambda", "prod");
    expect(within(screen.getByRole("dialog")).getByText("Rollback prompt")).toBeInTheDocument();
  });
});
