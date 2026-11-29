"use client";

import { useCallback } from "react";
import { PromptButton } from "@/components/prompt-button";
import { adoptionPrompt } from "./actions";

export function AdoptionPromptButton({ projectId, appId, appName, job }: { projectId: string; appId: string; appName: string; job: string }) {
  const load = useCallback(() => adoptionPrompt(projectId, appId, job), [projectId, appId, job]);

  return (
    <PromptButton
      load={load}
      filename={`adoption-prompt-${appName}.md`}
      label="Copy prompt"
      title="Adoption prompt"
      description="Paste this into Claude Code, Codex, Gemini or any coding agent. It carries the plan, the warnings and how to install locally."
      copied="Adoption prompt copied. Paste it into your coding agent."
      variant="outline"
    />
  );
}
