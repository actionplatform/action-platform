"use client";

import { useCallback } from "react";
import { PromptButton } from "@/components/prompt-button";
import { templatePrompt } from "./actions";
import type { TemplateItem } from "./template-item";

export function canPrompt(item: TemplateItem) {
  return item.type !== "cloud" && !item.plain && item.source === "official";
}

export function TemplatePromptButton({ item }: { item: TemplateItem }) {
  const load = useCallback(() => templatePrompt(item.type, item.name, item.stack ?? ""), [item.type, item.name, item.stack]);

  return (
    <PromptButton
      load={load}
      filename={`template-${item.name}-prompt.md`}
      label="Copy prompt"
      title={`Prompt for ${item.name}`}
      description="Paste this into Claude Code, Codex, Gemini or any coding agent. It creates an app from this template and takes its first release through the platform."
      copied="Template prompt copied. Paste it into your coding agent."
      variant="ghost"
      size="sm"
    />
  );
}
