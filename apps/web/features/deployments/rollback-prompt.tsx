"use client";

import { useCallback } from "react";
import { PromptButton } from "@/components/prompt-button";
import { Panel, PanelHeader } from "@/components/ui/panel";
import { rollbackPrompt } from "./actions";
import type { RollbackPair } from "./targets";

function RollbackPromptButton({ projectId, appId, pair }: { projectId: string; appId: string; pair: RollbackPair }) {
  const load = useCallback(() => rollbackPrompt(projectId, appId, pair.target, pair.stage), [projectId, appId, pair.target, pair.stage]);
  const slug = `${pair.target}${pair.stage ? `-${pair.stage}` : ""}`.replace(/[^A-Za-z0-9_.-]+/g, "-");

  return (
    <PromptButton
      load={load}
      filename={`rollback-prompt-${slug}.md`}
      size="sm"
      title="Rollback prompt"
      description="Paste this into Claude Code, Codex, Gemini or any coding agent. It carries what runs, the earlier releases, the risks and the steps to roll back."
      copied="Rollback prompt copied. Paste it into your coding agent."
    />
  );
}

export function RollbackPrompts({ projectId, appId, pairs }: { projectId: string; appId: string; pairs: RollbackPair[] }) {
  if (!pairs.length) return null;
  return (
    <Panel>
      <PanelHeader title="Rollback" description="A brief per target and scope for a coding agent to put the previous release back." />
      <ul aria-label="Rollback targets" className="divide-y divide-border-subtle">
        {pairs.map((p) => (
          <li key={`${p.target}:${p.stage ?? ""}`} className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 text-sm">
            <span className="min-w-0">
              <span className="font-mono text-[13px]">{p.target}</span>
              <span className="text-secondary"> · {p.stage ?? "no scope"} · runs </span>
              <span className="font-mono text-[13px]">{p.version}</span>
            </span>
            <RollbackPromptButton projectId={projectId} appId={appId} pair={p} />
          </li>
        ))}
      </ul>
    </Panel>
  );
}
