"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import type { Result } from "./result";

export function usePoll(tick: () => void, ms: number, enabled: boolean): void {
  const latest = useRef(tick);

  useEffect(() => {
    latest.current = tick;
  }, [tick]);

  useEffect(() => {
    if (!enabled) return;
    let timer: ReturnType<typeof setInterval> | null = null;
    const stop = () => {
      if (timer === null) return;
      clearInterval(timer);
      timer = null;
    };
    const start = () => {
      if (timer === null) timer = setInterval(() => latest.current(), ms);
    };
    const onVisibility = () => {
      if (document.hidden) {
        stop();
        return;
      }
      latest.current();
      start();
    };
    if (!document.hidden) start();
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      stop();
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [enabled, ms]);
}

export function useNow(enabled: boolean, ms: number): number {
  const [now, setNow] = useState(() => Date.now());
  usePoll(() => setNow(Date.now()), ms, enabled);
  return now;
}

type StatusPoll<T> = {
  enabled: boolean;
  ms: number;
  read: () => Promise<Result<T>>;
  signature: (data: T) => string;
  current: string;
};

export function useStatusPoll<T>({ enabled, ms, read, signature, current }: StatusPoll<T>): void {
  const router = useRouter();
  const seen = useRef(current);
  const busy = useRef(false);
  const latest = useRef({ read, signature });

  useEffect(() => {
    seen.current = current;
  }, [current]);

  useEffect(() => {
    latest.current = { read, signature };
  }, [read, signature]);

  usePoll(
    async () => {
      if (busy.current) return;
      busy.current = true;
      try {
        const found = await latest.current.read();
        if (!found.ok) return;
        const next = latest.current.signature(found.data);
        if (next === seen.current) return;
        seen.current = next;
        router.refresh();
      } finally {
        busy.current = false;
      }
    },
    ms,
    enabled,
  );
}
