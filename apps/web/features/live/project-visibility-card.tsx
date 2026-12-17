"use client";

import { useRef, useState } from "react";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { SegmentedControl } from "@/components/ui/segmented";
import { Switch } from "@/components/ui/switch";
import { cn } from "@/lib/utils";
import type { LiveAudience, LiveDetail, LiveSettingsRow } from "@/lib/v1";
import { saveLiveSettings } from "./actions";
import type { ProjectOption } from "./load";
import { AUDIENCES, DETAILS, summarySentence } from "./model";

const STACK = "@max-[480px]:h-auto @max-[480px]:grid-cols-1! @max-[480px]:[&>button]:min-h-11";

type Props = { project: ProjectOption; initial: LiveSettingsRow; title?: string; save?: typeof saveLiveSettings };

export function ProjectVisibilityCard({ project, initial, title, save = saveLiveSettings }: Props) {
  const [settings, setSettings] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [asking, setAsking] = useState(false);
  const committed = useRef(initial);
  const { enabled } = settings;

  const change = async (patch: Partial<LiveSettingsRow>) => {
    const next = { ...settings, ...patch };
    setSettings(next);
    setError(null);
    setSaving(true);

    try {
      const r = await save(project.id, next);

      if (r.ok) {
        committed.current = r.data;
        setSettings(r.data);
      } else {
        setSettings(committed.current);
        setError(r.error);
      }
    } catch {
      setSettings(committed.current);
      setError("The change could not be saved. Try again in a moment.");
    } finally {
      setSaving(false);
    }
  };

  const toggle = () => {
    if (enabled) setAsking(true);
    else void change({ enabled: true });
  };

  return (
    <Panel aria-label={title ?? project.name}>
      <PanelHeader
        title={title ?? project.name}
        description={enabled ? "Sharing activity on the web" : "Off. Activity stays on the machine"}
        aside={<Switch on={enabled} label={`Share ${project.name} on the web`} busy={saving} onClick={toggle} />}
      />
      <PanelBody className="@container space-y-4">
        <div className={cn("space-y-4 transition-opacity", !enabled && "opacity-40")}>
          <div className="space-y-2">
            <span className="text-xs text-secondary">Visible to</span>
            <SegmentedControl<LiveAudience> label={`Visible to, ${project.name}`} value={settings.audience} onChange={(audience) => void change({ audience })} options={AUDIENCES.map((a) => ({ id: a.id, label: a.label, hint: a.hint, disabled: !enabled }))} className={STACK} />
          </div>
          <div className="space-y-2">
            <span className="text-xs text-secondary">Detail</span>
            <SegmentedControl<LiveDetail> label={`Detail, ${project.name}`} value={settings.detail} onChange={(detail) => void change({ detail })} options={DETAILS.map((d) => ({ id: d.id, label: d.label, hint: d.hint, disabled: !enabled }))} className={STACK} />
          </div>
          <p className="text-[13px] leading-relaxed text-secondary">{summarySentence(settings)}</p>
        </div>
        {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
      </PanelBody>
      <ConfirmDialog
        open={asking}
        onClose={() => setAsking(false)}
        onConfirm={() => {
          setAsking(false);
          void change({ enabled: false });
        }}
        title={`Stop sharing ${project.name}?`}
        description="It hides existing activity for everyone who could see it."
        confirmLabel="Stop sharing"
        danger
      />
    </Panel>
  );
}
