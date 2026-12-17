"use client";

import { Crown, Info, Layers, ShieldCheck } from "lucide-react";
import { RadioCardGroup, type RadioCardOption } from "@/components/ui/radio-card";
import { SettingsCard } from "@/components/ui/settings-card";
import type { AgentSettings, AgentVisibility } from "@/lib/api/agents";
import { useAutosave } from "@/lib/use-autosave";
import { saveAgentSettings } from "./actions";
import { VISIBILITIES, visibilitySentence } from "./visibility";

const ICONS = { project: Layers, maintainers: ShieldCheck, owner: Crown } as const;

type Props = { project: { id: string; name: string }; initial: AgentSettings; save?: typeof saveAgentSettings };

export function AgentVisibilityPanel({ project, initial, save = saveAgentSettings }: Props) {
  const { value, status, error, change } = useAutosave(initial, (next) => save(project.id, next));
  const options: RadioCardOption<AgentVisibility>[] = VISIBILITIES.map((v) => ({ id: v.id, label: v.label, description: v.hint, icon: ICONS[v.id] }));

  return (
    <SettingsCard
      icon={ShieldCheck}
      title="Agent sessions"
      description="Who sees the coding agent runs registered on this project's apps."
      aside={
        <span role="status" aria-live="polite" className="min-w-14 text-right text-xs text-muted-foreground">
          {status === "saving" ? "Saving…" : status === "saved" ? "Saved" : ""}
        </span>
      }
    >
      <RadioCardGroup<AgentVisibility> legend="Visible to" value={value.visibility} options={options} onChange={(visibility) => change({ visibility })} columns={1} />
      <div className="flex min-h-14 items-start gap-2.5 rounded-md border border-border-subtle px-3 py-3">
        <Info className="mt-0.5 size-4 shrink-0 text-secondary" strokeWidth={1.75} aria-hidden />
        <p className="text-[13px] leading-5 text-secondary">{visibilitySentence(value.visibility)}</p>
      </div>
      {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
    </SettingsCard>
  );
}
