"use client";

import { Button } from "@/components/ui/button";
import { CopyButton } from "@/components/ui/copy-button";
import { Dialog } from "@/components/ui/dialog";

const COMMAND = "action-platform hub lint ./my-package";

export function LintDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Lint a folder"
      description="Score a package on your machine before you publish it. The CLI runs the same rules as the Registry."
      footer={<Button variant="ghost" onClick={onClose}>Close</Button>}
    >
      <div className="flex items-center justify-between gap-3 rounded-md border border-border bg-[#0e0e0e] px-3 py-2">
        <code className="min-w-0 truncate font-mono text-[13px]">{COMMAND}</code>
        <CopyButton text={COMMAND} />
      </div>
      <p className="mt-3 text-xs text-muted-foreground">Add --target to check one target, for example claude.</p>
    </Dialog>
  );
}
