"use client";

import { useCallback } from "react";
import { PromptButton } from "@/components/prompt-button";
import { contextPrompt } from "./actions";

export function ProjectContextButton({ projectId }: { projectId: string }) {
  const load = useCallback(() => contextPrompt(projectId), [projectId]);

  return (
    <PromptButton
      load={load}
      filename="project-context-prompt.md"
      label="Copy prompt"
      title="Project prompt"
      description="Paste this into Claude Code, Codex, Gemini or any coding agent. It carries the project's apps, what runs where, open vulnerabilities, recent activity and the git-flow rules."
      copied="Project prompt copied. Paste it into your coding agent."
    />
  );
}
