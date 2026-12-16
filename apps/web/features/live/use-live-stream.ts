"use client";

import { useEffect, useReducer, useRef, useState } from "react";
import { EVENT_NAMES, initialState, liveReducer, type LiveState, type Snapshot, type TaskRow } from "./model";

export const STREAM = "/api/v1/live/stream";
export const BACKOFF_MIN_MS = 1_000;
export const BACKOFF_MAX_MS = 30_000;
export const POLL_MS = 5_000;
export const FAILURES_BEFORE_POLLING = 3;
export const HIDDEN_MS = 60_000;

export type StreamStatus = "connecting" | "live" | "reconnecting" | "polling" | "paused";

export type SourceLike = {
  close: () => void;
  addEventListener: (type: string, listener: (event: MessageEvent<string>) => void) => void;
  onopen: ((event: Event) => void) | null;
  onerror: ((event: Event) => void) | null;
};

export type LiveApi = {
  snapshot: () => Promise<Snapshot | null>;
  task: (key: string) => Promise<TaskRow | null>;
};

type Options = {
  initial: Snapshot;
  projectId: string | null;
  api: LiveApi;
  eventSource?: (url: string) => SourceLike;
  random?: () => number;
  selected?: string | null;
};

export function backoff(failures: number, random: () => number = Math.random): number {
  const base = Math.min(BACKOFF_MIN_MS * 2 ** Math.max(0, failures - 1), BACKOFF_MAX_MS);

  return Math.round(base * (1 - 0.2 * random()));
}

export function streamUrl(projectId: string | null): string {
  return projectId ? `${STREAM}?project_id=${encodeURIComponent(projectId)}` : STREAM;
}

function parse(raw: string): Record<string, unknown> {
  try {
    const value: unknown = JSON.parse(raw);

    return value && typeof value === "object" ? (value as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}

function cursorOf(raw: string): number | null {
  return /^\d+$/.test(raw) ? Number(raw) : null;
}

export function useLiveStream({ initial, projectId, api, eventSource, random = Math.random, selected = null }: Options): { state: LiveState; status: StreamStatus } {
  const [state, dispatch] = useReducer(liveReducer, initial, initialState);
  const [status, setStatus] = useState<StreamStatus>("connecting");
  const latest = useRef({ api, eventSource, random });
  const asking = useRef(new Set<string>());
  const detailed = useRef(new Set<string>());
  const loading = useRef<() => void>(() => {});

  useEffect(() => {
    latest.current = { api, eventSource, random };
  }, [api, eventSource, random]);

  useEffect(() => {
    let source: SourceLike | null = null;
    let retry: ReturnType<typeof setTimeout> | null = null;
    let poll: ReturnType<typeof setInterval> | null = null;
    let hide: ReturnType<typeof setTimeout> | null = null;
    let failures = 0;
    let stopped = false;
    let paused = false;
    let reading = false;

    const load = async () => {
      if (reading || document.hidden) return;

      reading = true;

      try {
        const next = await latest.current.api.snapshot();

        if (!stopped && next) dispatch({ type: "load", snapshot: next });
      } finally {
        reading = false;
      }
    };

    loading.current = () => void load();

    const stopPolling = () => {
      if (poll) clearInterval(poll);

      poll = null;
    };

    const startPolling = () => {
      if (!poll) poll = setInterval(() => void load(), POLL_MS);
    };

    const close = () => {
      source?.close();
      source = null;
    };

    const connect = () => {
      if (stopped || paused) return;

      const open = latest.current.eventSource ?? (typeof EventSource === "undefined" ? null : (url: string) => new EventSource(url) as unknown as SourceLike);

      if (!open) {
        setStatus("polling");
        startPolling();
        return;
      }

      const opened = open(streamUrl(projectId));
      source = opened;

      opened.onopen = () => {
        if (source !== opened) return;

        const recovered = failures > 0;
        failures = 0;
        stopPolling();
        setStatus("live");

        if (recovered) void load();
      };

      opened.onerror = () => {
        if (source !== opened) return;

        close();
        failures += 1;

        if (failures >= FAILURES_BEFORE_POLLING) {
          setStatus("polling");
          startPolling();
        } else {
          setStatus("reconnecting");
        }

        retry = setTimeout(connect, backoff(failures, latest.current.random));
      };

      for (const name of EVENT_NAMES) {
        opened.addEventListener(name, (message) => {
          if (source === opened) dispatch({ type: "event", event: { id: cursorOf(message.lastEventId ?? ""), name, data: parse(message.data) } });
        });
      }

      opened.addEventListener("reset", () => {
        if (source !== opened) return;

        close();
        dispatch({ type: "reset" });
        connect();
      });
    };

    const onVisibility = () => {
      if (document.hidden) {
        hide ??= setTimeout(() => {
          paused = true;
          close();
          stopPolling();

          if (retry) clearTimeout(retry);

          setStatus("paused");
        }, HIDDEN_MS);

        return;
      }

      if (hide) clearTimeout(hide);

      hide = null;

      if (!paused) return;

      paused = false;
      failures = 0;
      setStatus("connecting");
      connect();
      void load();
    };

    document.addEventListener("visibilitychange", onVisibility);
    connect();

    return () => {
      stopped = true;
      close();
      stopPolling();
      document.removeEventListener("visibilitychange", onVisibility);

      if (retry) clearTimeout(retry);

      if (hide) clearTimeout(hide);
    };
  }, [projectId]);

  useEffect(() => {
    const wanted = [...state.pending];
    const open = state.tasks.find((t) => t.key === selected);

    if (selected && open && !open.stages && !detailed.current.has(selected)) {
      detailed.current.add(selected);
      wanted.push(selected);
    }

    for (const key of wanted) {
      if (asking.current.has(key)) continue;

      asking.current.add(key);
      latest.current.api.task(key).then(
        (task) => dispatch(task ? { type: "task", task } : { type: "gone", key }),
        () => dispatch({ type: "gone", key }),
      ).finally(() => asking.current.delete(key));
    }
  }, [state.pending, state.tasks, selected]);

  useEffect(() => {
    if (state.stale) loading.current();
  }, [state.stale]);

  return { state, status };
}
