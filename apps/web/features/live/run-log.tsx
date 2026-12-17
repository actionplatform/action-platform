"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { LogView } from "@/components/ui/log-view";
import { LogBuffer } from "@/lib/log-buffer";
import { usePoll } from "@/lib/use-poll";
import { utc } from "@/lib/time";
import type { LiveLogLine } from "@/lib/v1";
import { liveTaskLogs } from "./actions";

const POLL_MS = 5_000;
const PAGES = 20;
export const STATUS_ONLY = "This project shares status only. Log lines stay on the machine.";

type Props = {
  taskKey: string;
  running: boolean;
  statusOnly: boolean;
  head: number;
  polling: boolean;
  read?: typeof liveTaskLogs;
  onStepLines?: (lines: LiveLogLine[]) => void;
  onReset?: () => void;
};

function stamp(value: string): string {
  return utc(value).toLocaleTimeString("en-GB", { hour12: false });
}

export function RunLog({ taskKey, running, statusOnly, head, polling, read = liveTaskLogs, onStepLines, onReset }: Props) {
  const buffer = useRef(new LogBuffer());
  const next = useRef(0);
  const key = useRef(taskKey);
  const busy = useRef(false);
  const callbacks = useRef({ onStepLines, onReset });
  const [revision, setRevision] = useState(0);
  const [hidden, setHidden] = useState(statusOnly);
  const [error, setError] = useState<string | null>(null);

  callbacks.current = { onStepLines, onReset };

  useEffect(() => {
    key.current = taskKey;
    next.current = 0;
    buffer.current.reset();
    callbacks.current.onReset?.();
    setHidden(statusOnly);
    setError(null);
    setRevision((r) => r + 1);
  }, [taskKey, statusOnly]);

  const pull = useCallback(async () => {
    if (hidden || busy.current) return;

    busy.current = true;

    try {
      for (let page = 0; page < PAGES; page += 1) {
        const r = await read(taskKey, next.current);

        if (key.current !== taskKey) return;

        if (!r.ok) {
          setError(r.error);
          return;
        }

        setError(null);

        if (r.data.detail === "status_only") {
          setHidden(true);
          return;
        }

        const fresh = r.data.lines.filter((l) => l.line_no > next.current);

        if (fresh.length === 0) return;

        const own = fresh.filter((l) => !l.step_id);
        const stepped = fresh.filter((l) => l.step_id);

        buffer.current.append(own.map((l) => ({ seq: l.line_no, line: `${stamp(l.at)}  ${l.text}` })));

        if (stepped.length > 0) callbacks.current.onStepLines?.(stepped);

        next.current = r.data.next_after ?? fresh[fresh.length - 1].line_no;
        setRevision((v) => v + 1);

        if (r.data.next_after === null) return;
      }
    } finally {
      busy.current = false;
    }
  }, [taskKey, hidden, read]);

  useEffect(() => {
    void pull();
  }, [pull, head]);

  usePoll(() => void pull(), POLL_MS, running && polling && !hidden);

  const empty = hidden ? STATUS_ONLY : error ? error : running ? "Waiting for output…" : "No output recorded.";

  return <LogView lines={hidden ? [] : buffer.current.lines} total={hidden ? 0 : buffer.current.total} revision={revision} running={running && !hidden} empty={empty} maxHeight="max-h-80" />;
}
