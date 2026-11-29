import { describe, expect, it } from "vitest";
import { LogBuffer, MAX_LINES } from "./log-buffer";

const lines = (from: number, to: number) => Array.from({ length: to - from }, (_, i) => ({ seq: from + i, line: `l${from + i}` }));

describe("LogBuffer", () => {
  it("appends in place without replacing the array", () => {
    const buffer = new LogBuffer();
    const kept = buffer.lines;
    buffer.append(lines(0, 3));
    buffer.append(lines(3, 5));
    expect(buffer.lines).toBe(kept);
    expect(buffer.lines.map((l) => l.seq)).toEqual([0, 1, 2, 3, 4]);
    expect(buffer.total).toBe(5);
  });

  it("keeps the last lines once it grows past the cap and counts what it dropped", () => {
    const buffer = new LogBuffer();
    buffer.append(lines(0, MAX_LINES * 2));
    expect(buffer.lines.length).toBe(MAX_LINES);
    expect(buffer.lines[0].seq).toBe(MAX_LINES);
    expect(buffer.lines.at(-1)?.seq).toBe(MAX_LINES * 2 - 1);
    expect(buffer.dropped).toBe(MAX_LINES);
    expect(buffer.total).toBe(MAX_LINES * 2);
  });

  it("resets", () => {
    const buffer = new LogBuffer();
    buffer.append(lines(0, MAX_LINES * 2));
    buffer.reset();
    expect(buffer.lines).toEqual([]);
    expect(buffer.total).toBe(0);
  });
});
