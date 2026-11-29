"use client";

import { useCallback } from "react";
import { PromptButton } from "@/components/prompt-button";
import { gitflowFixPrompt } from "./actions";

type Props = { projectId: string; registryId: string; label?: string };

export function GitflowPromptButton({ projectId, registryId, label = "Copy fix prompt" }: Props) {
  const load = useCallback(() => gitflowFixPrompt(projectId, registryId), [projectId, registryId]);

  return (
    <PromptButton
      load={load}
      filename="gitflow-fix-prompt.md"
      label={label}
      title="Git-flow fix prompt"
      description="Paste this into Claude Code, Codex, Gemini or any coding agent. It names the branch and commits that break the rules and how to fix and re-audit them."
      copied="Fix prompt copied. Paste it into your coding agent."
    />
  );
}
