"use client";

import { useCallback } from "react";
import { useStatusPoll } from "@/lib/use-poll";
import { tearingDown } from "../actions";

const POLL_MS = 4000;

function signature(ids: string[]): string {
  return JSON.stringify([...ids].sort());
}

export function LiveList({ tearing, projectId = null }: { tearing: string[]; projectId?: string | null }) {
  const read = useCallback(() => tearingDown(projectId), [projectId]);
  useStatusPoll({ enabled: tearing.length > 0, ms: POLL_MS, read, signature, current: signature(tearing) });

  return null;
}
