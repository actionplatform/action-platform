"use client";

import { useCallback } from "react";
import { PromptButton } from "@/components/prompt-button";
import { appContextPrompt } from "./actions";

type Props = { projectId: string; appId: string; label?: string; variant?: "outline" | "default" };

export function AppContextButton({ projectId, appId, label = "Copy prompt", variant = "outline" }: Props) {
  const load = useCallback(() => appContextPrompt(projectId, appId), [projectId, appId]);

  return (
    <PromptButton
      load={load}
      filename={`app-context-prompt-${appId}.md`}
      label={label}
      title="App context prompt"
      description="Paste this into Claude Code, Codex, Gemini or any coding agent before it works on this app. It carries the repository, the branches, what runs where, the CI and the git-flow rules."
      copied="App context prompt copied. Paste it into your coding agent."
      variant={variant}
    />
  );
}
