import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { longDate, weekLabel } from "./format";
import type { Finding, TrendWeek } from "./types";

const HEIGHT = 110;

export function acceptedNote(accepted: Finding[]): string | null {
  if (accepted.length === 0) return null;
  const parts = accepted.map((f) => `${f.package} in ${f.apps.map((a) => a.name).join(", ")}${f.accepted_risk!.until ? `, until ${longDate(f.accepted_risk!.until)}` : ""}${f.fixed_in ? "" : " — no compatible fix yet"}`);
  return `${accepted.length} accepted ${accepted.length === 1 ? "risk" : "risks"}: ${parts.join("; ")}.`;
}

export function TrendCard({ weeks, accepted }: { weeks: TrendWeek[]; accepted: Finding[] }) {
  const peak = Math.max(1, ...weeks.flatMap((w) => [w.opened, w.fixed]));
  const note = acceptedNote(accepted);
  const label = `Opened versus fixed vulnerabilities per week for the last ${weeks.length} weeks. ${weeks.map((w) => `Week of ${weekLabel(w.start)}: ${w.opened} opened, ${w.fixed} fixed`).join(". ")}.`;
  const bar = (n: number) => ({ height: Math.max(3, Math.round((n / peak) * HEIGHT)) });

  return (
    <Panel>
      <PanelHeader title={`Last ${weeks.length} weeks`} aside={<span className="text-xs text-secondary">opened · fixed</span>} />
      <PanelBody className="flex flex-col gap-3.5">
        <div role="img" aria-label={label} className="grid items-end gap-3" style={{ gridTemplateColumns: `repeat(${Math.max(1, weeks.length)}, minmax(0, 1fr))` }}>
          {weeks.map((w) => (
            <div key={w.start} className="flex flex-col items-center gap-1.5">
              <div className="flex items-end gap-1" style={{ height: HEIGHT }}>
                <div className="flex flex-col items-center justify-end gap-0.5"><span className="text-[11px] tabular-nums text-secondary">{w.opened}</span><div className="w-3.5 rounded-t-[3px] bg-foreground" style={bar(w.opened)} /></div>
                <div className="flex flex-col items-center justify-end gap-0.5"><span className="text-[11px] tabular-nums text-secondary">{w.fixed}</span><div className="w-3.5 rounded-t-[3px] border border-border-hover bg-surface-hover" style={bar(w.fixed)} /></div>
              </div>
              <span className="text-[11px] text-secondary">{weekLabel(w.start)}</span>
            </div>
          ))}
        </div>
        <div className="flex gap-4 text-xs text-secondary">
          <span className="inline-flex items-center gap-1.5"><span aria-hidden className="size-2.5 rounded-sm bg-foreground" />Opened</span>
          <span className="inline-flex items-center gap-1.5"><span aria-hidden className="size-2.5 rounded-sm border border-border-hover bg-surface-hover" />Fixed</span>
        </div>
        {note && <p className="text-[13px] text-secondary">{note}</p>}
      </PanelBody>
    </Panel>
  );
}
