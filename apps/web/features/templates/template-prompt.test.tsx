import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TemplateCard } from "./template-card";
import type { TemplateItem } from "./template-item";

const mocks = vi.hoisted(() => ({ templatePrompt: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/features/configuration/actions", () => ({ setCloudTarget: vi.fn() }));
vi.mock("./actions", () => ({ templatePrompt: mocks.templatePrompt }));

const MARKDOWN = "# Create an app from the fastapi template\n\n## Goal\n";
const write = vi.fn(async () => undefined);

function item(over: Partial<TemplateItem> = {}): TemplateItem {
  return {
    id: "official:web/python/fastapi",
    name: "fastapi",
    description: "FastAPI service",
    categoryId: "web",
    categoryLabel: "Web",
    type: "web",
    stack: "python",
    language: "Python",
    isDefault: true,
    href: "/projects/_/apps/new?type=web&stack=python&template=fastapi",
    icon: null,
    stackIcon: null,
    source: "official",
    plain: false,
    url: null,
    ...over,
  };
}

describe("template prompt", () => {
  beforeEach(() => {
    mocks.templatePrompt.mockReset();
    mocks.templatePrompt.mockResolvedValue({ ok: true, data: MARKDOWN });
    write.mockClear();
    Object.defineProperty(navigator, "clipboard", { value: { writeText: write }, configurable: true });
  });
  afterEach(cleanup);

  it("previews the prompt of that template", async () => {
    render(<TemplateCard item={item()} targets={[]} />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    expect(await screen.findByLabelText("Prompt preview")).toHaveTextContent("## Goal");
    expect(mocks.templatePrompt).toHaveBeenCalledWith("web", "fastapi", "python");
  });

  it("copies the markdown and tells it", async () => {
    render(<TemplateCard item={item()} targets={[]} />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    await screen.findByLabelText("Prompt preview");
    await act(async () => { fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Copy" })); });
    expect(write).toHaveBeenCalledWith(MARKDOWN);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Template prompt copied"));
  });

  it("is not on a cloud overlay or a custom source", () => {
    render(<TemplateCard item={item({ type: "cloud", href: null })} targets={[]} />);
    expect(screen.queryByRole("button", { name: "Copy prompt" })).toBeNull();
    cleanup();
    render(<TemplateCard item={item({ source: "mine" })} targets={[]} />);
    expect(screen.queryByRole("button", { name: "Copy prompt" })).toBeNull();
  });
});
