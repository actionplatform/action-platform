import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TranscriptEntries } from "./transcript-entries";

let search = "";
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams(search) }));

const entries = Array.from({ length: 24 }, (_, i) => ({ role: "assistant", content: `step ${i + 1}` }));

afterEach(() => {
  cleanup();
  search = "";
});

describe("TranscriptEntries", () => {
  it("shows one page of the transcript", () => {
    render(<TranscriptEntries entries={entries} />);

    expect(screen.getByText("step 10")).toBeInTheDocument();
    expect(screen.queryByText("step 11")).toBeNull();
    expect(screen.getByText("1–10 of 24 entries")).toBeInTheDocument();
  });

  it("follows the page in the URL", () => {
    search = "transcript_page=3";
    render(<TranscriptEntries entries={entries} />);

    expect(screen.getByText("step 24")).toBeInTheDocument();
    expect(screen.getByText("21–24 of 24 entries")).toBeInTheDocument();
  });
});
