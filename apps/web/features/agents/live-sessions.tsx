"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";

export const STREAM = "/api/v1/events/stream";
export const POLL_MS = 15_000;
export const RETRY_MS = 3_000;
export const RETRY_MAX_MS = 60_000;
export const SETTLE_MS = 500;
export const SESSION_KINDS = ["session.created", "session.updated", "session.closed"] as const;

type StreamEvent = { app_id: string | null };

function forApp(data: string, appId: string): boolean {
  try {
    return (JSON.parse(data) as StreamEvent).app_id === appId;
  } catch {
    return false;
  }
}

export function LiveSessions({ appId, onConnection }: { appId: string; onConnection?: (live: boolean) => void }) {
  const router = useRouter();
  const report = useRef(onConnection);

  useEffect(() => {
    report.current = onConnection;
  }, [onConnection]);

  useEffect(() => {
    let source: EventSource | null = null;
    let poll: ReturnType<typeof setInterval> | null = null;
    let retry: ReturnType<typeof setTimeout> | null = null;
    let settle: ReturnType<typeof setTimeout> | null = null;
    let failures = 0;
    let stopped = false;

    const refresh = () => {
      if (settle) return;

      settle = setTimeout(() => {
        settle = null;
        router.refresh();
      }, SETTLE_MS);
    };

    const startPolling = () => {
      if (!poll) poll = setInterval(() => router.refresh(), POLL_MS);
    };

    const stopPolling = () => {
      if (poll) clearInterval(poll);

      poll = null;
    };

    const onEvent = (message: MessageEvent<string>) => {
      if (forApp(message.data, appId)) refresh();
    };

    const connect = () => {
      if (stopped) return;

      if (typeof EventSource === "undefined") {
        startPolling();
        return;
      }

      const opened = new EventSource(STREAM);
      source = opened;
      opened.onopen = () => {
        if (failures > 0) refresh();

        failures = 0;
        stopPolling();
        report.current?.(true);
      };
      opened.onerror = () => {
        startPolling();
        report.current?.(false);

        if (opened.readyState !== EventSource.CLOSED) return;

        opened.close();
        failures += 1;
        retry = setTimeout(connect, Math.min(RETRY_MS * 2 ** (failures - 1), RETRY_MAX_MS));
      };

      for (const kind of SESSION_KINDS) opened.addEventListener(kind, onEvent);
    };

    connect();

    return () => {
      stopped = true;
      report.current?.(false);
      source?.close();
      stopPolling();

      if (retry) clearTimeout(retry);

      if (settle) clearTimeout(settle);
    };
  }, [appId, router]);

  return null;
}
