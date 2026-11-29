"use client";

import { useCallback } from "react";
import { PromptButton } from "@/components/prompt-button";
import { fixPrompt } from "./actions";
import type { Filter } from "./types";

type Props = { projectId: string; filter: Filter; vuln?: string; label?: string; variant?: "outline" | "default" };

export function FixPromptButton({ projectId, filter, vuln, label = "Copy fix prompt", variant = "outline" }: Props) {
  const load = useCallback(() => fixPrompt(projectId, filter, vuln), [projectId, filter, vuln]);

  return (
    <PromptButton
      load={load}
      filename={`security-fix-prompt${vuln ? `-${vuln}` : ""}.md`}
      label={label}
      title="Fix prompt"
      description="Paste this into Claude Code, Codex, Gemini or any coding agent. It carries the rules, the context and every vulnerability."
      copied="Fix prompt copied. Paste it into your coding agent."
      variant={variant}
    />
  );
}
