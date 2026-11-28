"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/input";
import { call } from "@/lib/call";
import { acceptRisk } from "./actions";
import type { Finding } from "./types";

function tomorrow(): string {
  const d = new Date();
  d.setUTCDate(d.getUTCDate() + 1);
  return d.toISOString().slice(0, 10);
}

export function AcceptRiskDialog({ projectId, finding, open, onClose }: { projectId: string; finding: Finding; open: boolean; onClose: () => void }) {
  const router = useRouter();
  const [reason, setReason] = useState("");
  const [until, setUntil] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  useEffect(() => {
    if (open) { setReason(""); setUntil(""); setError(null); }
  }, [open]);

  const submit = () =>
    start(async () => {
      setError(null);
      const r = await call(() => acceptRisk(projectId, { vuln_id: finding.id, app_id: null, reason, until }), (e) => ({ ok: false as const, error: e }));
      if (!r.ok) { setError(r.error); return; }
      onClose();
      router.refresh();
    });

  const ready = reason.trim().length > 0 && until.length > 0;

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Accept risk"
      description={<>{finding.package} <span className="font-mono">{finding.id}</span> stays open until the date you set, then it counts again.</>}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={pending}>Cancel</Button>
          <Button onClick={submit} disabled={!ready || pending} aria-busy={pending || undefined}>{pending ? "Working…" : "Accept risk"}</Button>
        </>
      }
    >
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); if (ready && !pending) submit(); }}>
        <Field label="Reason">
          <Textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why this can wait" autoFocus />
        </Field>
        <Field label="Accepted until">
          <Input type="date" value={until} min={tomorrow()} onChange={(e) => setUntil(e.target.value)} />
        </Field>
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </form>
    </Dialog>
  );
}
