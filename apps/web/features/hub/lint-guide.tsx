"use client";

import { CopyButton } from "@/components/ui/copy-button";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";

const COMMAND = "action-platform hub lint ./my-package";

export function LintGuide() {
  return (
    <Panel>
      <PanelHeader title="Lint a folder" />
      <PanelBody className="space-y-3">
        <div className="flex items-center justify-between gap-3 rounded-md border border-border bg-background px-3 py-2">
          <code className="min-w-0 truncate font-mono text-[13px]">{COMMAND}</code>
          <CopyButton text={COMMAND} />
        </div>
        <p className="text-xs text-muted-foreground">Add --target to check one target, for example claude.</p>
      </PanelBody>
    </Panel>
  );
}
