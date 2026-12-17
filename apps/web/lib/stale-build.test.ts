import { UnrecognizedActionError } from "next/dist/client/components/unrecognized-action-error";
import { describe, expect, it, vi } from "vitest";
import { fresh, reloadOnce } from "./stale-build";

function memory(): Pick<Storage, "getItem" | "setItem"> {
  const data = new Map<string, string>();

  return { getItem: (k) => data.get(k) ?? null, setItem: (k, v) => void data.set(k, v) };
}

describe("fresh", () => {
  it("returns the action result", async () => {
    expect(await fresh(async () => 7)).toBe(7);
  });

  it("reloads instead of throwing when the server lost the action", async () => {
    const onStale = vi.fn();
    const result = await fresh(async () => {
      throw new UnrecognizedActionError("Server Action \"x\" was not found on the server.");
    }, onStale);

    expect(result).toBeNull();
    expect(onStale).toHaveBeenCalledOnce();
  });

  it("rethrows other errors", async () => {
    await expect(fresh(async () => {
      throw new Error("boom");
    }, vi.fn())).rejects.toThrow("boom");
  });
});

describe("reloadOnce", () => {
  it("reloads a page only once", () => {
    const storage = memory();
    const reload = vi.fn();

    reloadOnce(storage, reload);
    reloadOnce(storage, reload);

    expect(reload).toHaveBeenCalledOnce();
  });
});
