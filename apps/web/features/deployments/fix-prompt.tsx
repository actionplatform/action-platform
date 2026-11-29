"use client";

import { useCallback } from "react";
import { PromptButton } from "@/components/prompt-button";
import { deployFixPrompt } from "./actions";
import type { FailedDeployment } from "./job-state";

export function DeployFixPromptButton({ projectId, appId, deployment, labelled = false }: { projectId: string; appId: string; deployment: FailedDeployment; labelled?: boolean }) {
  const load = useCallback(() => deployFixPrompt(projectId, appId, deployment.id), [projectId, appId, deployment.id]);

  return (
    <PromptButton
      load={load}
      filename={`deploy-fix-prompt-${deployment.target}.md`}
      label={labelled ? `Copy prompt: ${deployment.target}` : "Copy prompt"}
      title="Fix the failed deploy"
      description="Paste this into Claude Code, Codex, Gemini or any coding agent. It carries the error, the logs, the readiness, the CI run and the steps to fix and redeploy."
      copied="Prompt copied. Paste it into your coding agent."
      size="sm"
    />
  );
}
