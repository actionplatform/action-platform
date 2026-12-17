"use client";

import { useCallback, useRef, useState } from "react";
import type { Result } from "@/lib/result";

export type SaveStatus = "idle" | "saving" | "saved";

const UNSAVED = "The change could not be saved. Try again in a moment.";

export function useAutosave<T extends object>(initial: T, save: (value: T) => Promise<Result<T>>) {
  const [value, setValue] = useState(initial);
  const [status, setStatus] = useState<SaveStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const committed = useRef(initial);
  const desired = useRef(initial);
  const queue = useRef<Promise<void>>(Promise.resolve());
  const waiting = useRef(0);
  const failure = useRef<string | null>(null);

  const change = useCallback(
    (patch: Partial<T>) => {
      const next = { ...desired.current, ...patch };
      desired.current = next;
      waiting.current += 1;
      failure.current = null;
      setValue(next);
      setError(null);
      setStatus("saving");

      queue.current = queue.current.then(async () => {
        try {
          const r = await save(next);

          if (r.ok) committed.current = r.data;
          else failure.current = r.error;
        } catch {
          failure.current = UNSAVED;
        }

        waiting.current -= 1;

        if (waiting.current > 0) return;

        desired.current = committed.current;
        setValue(committed.current);
        setError(failure.current);
        setStatus(failure.current ? "idle" : "saved");
      });
    },
    [save],
  );

  return { value, status, error, change };
}
