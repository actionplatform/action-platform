"use client";

import { useCallback } from "react";
import { PromptButton } from "@/components/prompt-button";
import { ciFixPrompt } from "./actions";

type Props = { projectId: string; appId: string; job: string; number: number };

export function CiFixPromptButton({ projectId, appId, job, number }: Props) {
  const load = useCallback(() => ciFixPrompt(projectId, appId, job, number), [projectId, appId, job, number]);

  return (
    <PromptButton
      load={load}
      filename={`ci-fix-prompt-${number}.md`}
      label="Copy prompt"
      title="Fix prompt"
      description="Paste this into Claude Code, Codex, Gemini or any coding agent. It carries the run, the failed stage, the tail of its log and the rules."
      copied="Fix prompt copied. Paste it into your coding agent."
      size="sm"
    />
  );
}
