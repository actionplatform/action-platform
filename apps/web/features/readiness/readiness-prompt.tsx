"use client";

import { useCallback } from "react";
import { PromptButton } from "@/components/prompt-button";
import { readinessPrompt } from "./actions";

type Props = { projectId: string; appId: string; tag: string; stage: string };

export function ReadinessPromptButton({ projectId, appId, tag, stage }: Props) {
  const load = useCallback(() => readinessPrompt(projectId, appId, tag, stage), [projectId, appId, tag, stage]);

  return (
    <PromptButton
      load={load}
      filename={`readiness-${stage}-${tag.replace(/[^\w.-]+/g, "-")}.md`}
      label="Copy prompt"
      title="Readiness prompt"
      description="Paste this into Claude Code, Codex, Gemini or any coding agent. It carries every failed check with its fix, how to apply it and how to re-check."
      copied="Readiness prompt copied. Paste it into your coding agent."
      size="sm"
    />
  );
}
