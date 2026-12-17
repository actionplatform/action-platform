"use client";

import { Activity, Building2, FileText, Info, Layers, List, User, Users } from "lucide-react";
import { useState } from "react";
import { ConfirmDialog } from "@/components/ui/dialog";
import { RadioCardGroup, type RadioCardOption } from "@/components/ui/radio-card";
import { SettingsCard } from "@/components/ui/settings-card";
import { Switch } from "@/components/ui/switch";
import { useAutosave } from "@/lib/use-autosave";
import type { LiveAudience, LiveDetail, LiveSettingsRow } from "@/lib/v1";
import { saveLiveSettings } from "./actions";
import type { ProjectOption } from "./load";
import { audienceHint, AUDIENCES, DETAILS, summarySentence } from "./model";

const AUDIENCE_ICONS = { me: User, team: Users, project: Layers, org: Building2 } as const;
const DETAIL_ICONS = { status: List, logs: FileText } as const;

type Props = { project: ProjectOption; initial: LiveSettingsRow; teamName?: string | null; save?: typeof saveLiveSettings; className?: string };

export function ProjectVisibilityCard({ project, initial, teamName = null, save = saveLiveSettings, className }: Props) {
  const { value: settings, status, error, change } = useAutosave(initial, (next) => save(project.id, next));
  const [asking, setAsking] = useState(false);
  const { enabled } = settings;

  const audiences: RadioCardOption<LiveAudience>[] = AUDIENCES.map((a) => ({ id: a.id, label: a.label, description: audienceHint(a.id, teamName), icon: AUDIENCE_ICONS[a.id] }));
  const details: RadioCardOption<LiveDetail>[] = DETAILS.map((d) => ({ id: d.id, label: d.label, description: d.hint, icon: DETAIL_ICONS[d.id] }));

  const toggle = () => {
    if (enabled) setAsking(true);
    else change({ enabled: true });
  };

  return (
    <SettingsCard
      icon={Activity}
      title="Live sharing"
      description="Share project activity on the web."
      className={className}
      aside={
        <div className="flex items-center gap-3">
          <span role="status" aria-live="polite" className="text-right sm:min-w-14 text-xs text-muted-foreground">
            {status === "saving" ? "Saving…" : status === "saved" ? "Saved" : ""}
          </span>
          <Switch on={enabled} label={`Share ${project.name} on the web`} busy={status === "saving"} onClick={toggle} />
        </div>
      }
    >
      <RadioCardGroup<LiveAudience> legend="Visible to" value={settings.audience} options={audiences} onChange={(audience) => change({ audience })} disabled={!enabled} />
      <RadioCardGroup<LiveDetail> legend="Detail level" value={settings.detail} options={details} onChange={(detail) => change({ detail })} disabled={!enabled} />
      <div className="mt-auto flex min-h-14 items-start gap-2.5 rounded-md border border-border-subtle px-3 py-3">
        <Info className="mt-0.5 size-4 shrink-0 text-secondary" strokeWidth={1.75} aria-hidden />
        <p className="text-[13px] leading-5 text-secondary">{summarySentence(settings, teamName)}</p>
      </div>
      {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
      <ConfirmDialog
        open={asking}
        onClose={() => setAsking(false)}
        onConfirm={() => {
          setAsking(false);
          change({ enabled: false });
        }}
        title={`Stop sharing ${project.name}?`}
        description="It hides existing activity for everyone who could see it."
        confirmLabel="Stop sharing"
        danger
      />
    </SettingsCard>
  );
}
