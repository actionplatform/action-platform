"use client";

import { Cpu } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { SegmentedControl } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import type { Grants } from "@/lib/permissions";
import type { ChangeMode, RuntimeRow } from "@/lib/v1";
import { changeRuntime } from "./actions";
import { FLOW_ABOUT } from "./change-runs";
import { changeBlocker, optionLabel, problemsOf, RUNTIME_STATUS } from "./runtime";

type Props = { projectId: string; appId: string; can: Grants; view: RuntimeRow; defaultMode: ChangeMode };

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-secondary">{label}</dt>
      <dd className="truncate font-mono text-[13px]">{value}</dd>
    </div>
  );
}

export function RuntimeCard({ projectId, appId, can, view, defaultMode }: Props) {
  const router = useRouter();
  const [next, setNext] = useState(view.configured ?? view.options?.[view.options.length - 1]?.id ?? "");
  const [mode, setMode] = useState<ChangeMode>(defaultMode);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const status = RUNTIME_STATUS[view.status];
  const problems = problemsOf(view);
  const blocker = changeBlocker(view, can, mode, next);
  const editable = !!can["app.configure"];

  const submit = () => start(async () => {
    setError(null);
    const r = await changeRuntime(projectId, appId, next.trim(), mode);
    if (!r.ok) { setError(r.error); return; }
    router.push(`/projects/${projectId}/apps/${appId}?run=${r.data.id}`);
  });

  return (
    <Panel>
      <PanelHeader
        title={<><Cpu className="size-4 text-secondary" strokeWidth={1.75} /> Runtime</>}
        description="The language runtime the app runs on, [project] runtime in platform.toml. The overlay renders it into the deploy target's files, the build and readiness read it. A change goes to the repository as a change run."
        aside={<Badge tone={status.tone}>{status.label}</Badge>}
      />
      <PanelBody className="space-y-4 text-sm">
        <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Fact label="Language" value={view.language || "—"} />
          <Fact label="Current version" value={view.configured ?? "Not set"} />
          <Fact label="Repository declares" value={view.declared ?? "Nothing declared"} />
        </dl>
        {problems.length > 0 && (
          <ul className="space-y-1.5">
            {problems.map((p) => (
              <li key={p.detail} className="text-[13px]">
                <span>{p.detail}</span>
                {p.fix && <span className="block text-secondary">{p.fix}</span>}
              </li>
            ))}
          </ul>
        )}
        {editable && (
          <div className="space-y-3 border-t border-border pt-4">
            {view.options ? (
              <Select value={next} onChange={setNext} aria-label="Runtime" mono options={view.options.map((o) => ({ value: o.id, label: o.id, hint: optionLabel(o) }))} className="max-w-sm" />
            ) : (
              <Input value={next} onChange={(e) => setNext(e.target.value)} aria-label="Runtime" placeholder="python3.12" className="max-w-sm font-mono" />
            )}
            <SegmentedControl<ChangeMode> label="Flow" value={mode} onChange={setMode} options={[{ id: "automatic", label: "Automatic" }, { id: "manual", label: "Manual" }]} className="max-w-xs" />
            <p className="text-[13px] text-secondary">{FLOW_ABOUT[mode]}</p>
            <div className="flex items-center gap-3">
              <Button onClick={submit} disabled={pending || !!blocker}>{pending ? "Starting…" : mode === "automatic" ? "Change and merge" : "Change and open PR"}</Button>
              {blocker && <span className="text-[13px] text-secondary">{blocker}</span>}
            </div>
          </div>
        )}
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2">{error}</div>}
      </PanelBody>
    </Panel>
  );
}
