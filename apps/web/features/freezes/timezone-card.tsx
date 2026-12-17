"use client";

import { Globe } from "lucide-react";
import { useMemo, useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { StickyActions } from "@/components/ui/sticky-actions";
import { setTimezone } from "./actions";

export function zoneNames(current: string): string[] {
  let names: string[] = [];
  try {
    names = Intl.supportedValuesOf("timeZone");
  } catch {
    names = [];
  }
  return Array.from(new Set(["UTC", current, ...names])).filter(Boolean);
}

export function TimezoneCard({ initial, canManage }: { initial: string | null; canManage: boolean }) {
  const [saved, setSaved] = useState(initial);
  const [zone, setZone] = useState(initial ?? "UTC");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const options = useMemo(() => zoneNames(initial ?? "UTC").map((z) => ({ value: z, label: z.replaceAll("_", " ") })), [initial]);
  if (saved === null) return null;

  const save = () => {
    setError(null);
    setNotice(null);
    start(async () => {
      const r = await setTimezone(zone);
      if (!r.ok) { setError(r.error); return; }
      setSaved(r.data);
      setNotice("Saved — freezes keep their wall-clock hours in the new zone.");
    });
  };

  return (
    <Panel>
      <PanelHeader title={<><Globe className="size-4 text-secondary" strokeWidth={1.75} /> Time zone</>} description="Freeze windows and the Calendar are read in this zone." />
      <PanelBody className="space-y-2 text-sm">
        {canManage ? (
          <div className="flex flex-wrap items-center gap-2">
            <select aria-label="Time zone" value={zone} onChange={(e) => setZone(e.target.value)} className="h-9 w-full max-w-xs px-3 text-sm">
              {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </div>
        ) : (
          <p>{saved}</p>
        )}
        {notice && <p role="status" className="text-[13px] text-foreground">{notice}</p>}
        {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
        {canManage && (
          <StickyActions className="flex justify-end">
            <Button onClick={save} loading={pending} disabled={zone === saved}>Save</Button>
          </StickyActions>
        )}
      </PanelBody>
    </Panel>
  );
}
