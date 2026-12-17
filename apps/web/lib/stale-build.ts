const RELOADED = "stale-build-reloaded";

export function staleAction(e: unknown): boolean {
  return e instanceof Error && e.name === "UnrecognizedActionError";
}

export function reloadOnce(storage: Pick<Storage, "getItem" | "setItem"> = window.sessionStorage, reload: () => void = () => window.location.reload()): void {
  if (storage.getItem(RELOADED) === window.location.href) return;

  storage.setItem(RELOADED, window.location.href);
  reload();
}

export async function fresh<T>(action: () => Promise<T>, onStale: () => void = reloadOnce): Promise<T | null> {
  try {
    return await action();
  } catch (e) {
    if (!staleAction(e)) throw e;

    onStale();

    return null;
  }
}
