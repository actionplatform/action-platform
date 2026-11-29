"use client";

import { useCallback } from "react";
import { PromptButton } from "@/components/prompt-button";
import { connectionFixPrompt } from "./actions";

export function ConnectionFixPromptButton({ slug, name }: { slug: string; name: string }) {
  const load = useCallback(() => connectionFixPrompt(slug), [slug]);

  return (
    <PromptButton
      load={load}
      filename={`connection-fix-prompt-${slug}.md`}
      title={`Fix the ${name} connection`}
      description="Paste this into Claude Code, Codex, Gemini or any coding agent. It carries the check's answer, its facts and the steps to fix it, never a secret."
      copied="Fix prompt copied. Paste it into your coding agent."
    />
  );
}
