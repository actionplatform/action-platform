"use client";

import { RefreshCw } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { call } from "@/lib/call";
import { useStatusPoll } from "@/lib/use-poll";
import { scanProject, scanState } from "./actions";

const POLL_MS = 5000;

function scanSignature({ scanning }: { scanning: boolean }): string {
  return String(scanning);
}

export function ScanButton({ projectId, scanning, variant = "outline" }: { projectId: string; scanning: boolean; variant?: "outline" | "default" }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const [error, setError] = useState<string | null>(null);

  const read = useCallback(() => scanState(projectId), [projectId]);
  useStatusPoll({ enabled: scanning, ms: POLL_MS, read, signature: scanSignature, current: scanSignature({ scanning }) });

  const run = () =>
    start(async () => {
      setError(null);
      const r = await call(() => scanProject(projectId), (e) => ({ ok: false as const, error: e }));
      if (!r.ok) setError(r.error);
      else router.refresh();
    });

  const busy = pending || scanning;
  return (
    <>
      <Button variant={variant} onClick={run} disabled={busy} aria-busy={busy || undefined}>
        <RefreshCw className={busy ? "size-4 animate-spin" : "size-4"} strokeWidth={1.75} aria-hidden />
        {busy ? "Scanning…" : "Scan now"}
      </Button>
      {error && <span role="alert" className="text-[13px] text-status-bad">{error}</span>}
    </>
  );
}
