"use client";

import { useRef, useState } from "react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { SegmentedControl } from "@/components/ui/segmented";
import type { AgentSettings, AgentVisibility } from "@/lib/api/agents";
import { saveAgentSettings } from "./actions";
import { VISIBILITIES, visibilitySentence } from "./visibility";

const STACK = "@max-[480px]:h-auto @max-[480px]:grid-cols-1! @max-[480px]:[&>button]:min-h-11";

type Props = { project: { id: string; name: string }; initial: AgentSettings; save?: typeof saveAgentSettings };

export function AgentVisibilityPanel({ project, initial, save = saveAgentSettings }: Props) {
  const [settings, setSettings] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const committed = useRef(initial);

  const change = async (visibility: AgentVisibility) => {
    setSettings({ visibility });
    setError(null);

    try {
      const r = await save(project.id, { visibility });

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
    }
  };

  return (
    <Panel aria-label="Agent sessions">
      <PanelHeader title="Agent sessions" description="Who sees the coding agent runs registered on this project's apps" />
      <PanelBody className="@container space-y-4">
        <div className="space-y-2">
          <span className="text-xs text-secondary">Visible to</span>
          <SegmentedControl<AgentVisibility> label={`Agent sessions visible to, ${project.name}`} value={settings.visibility} onChange={(v) => void change(v)} options={VISIBILITIES.map((v) => ({ id: v.id, label: v.label, hint: v.hint }))} className={STACK} />
        </div>
        <p className="text-[13px] leading-relaxed text-secondary">{visibilitySentence(settings.visibility)}</p>
        {error && <p role="alert" className="text-[13px] text-status-bad">{error}</p>}
      </PanelBody>
    </Panel>
  );
}
