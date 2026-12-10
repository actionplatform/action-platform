"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { LintDialog } from "./lint-dialog";
import { PublishDialog, type PublishTarget } from "./publish-dialog";

export function HubActions() {
  const [lint, setLint] = useState(false);
  const [publish, setPublish] = useState(false);

  return (
    <>
      <Button variant="outline" onClick={() => setLint(true)}>Lint a folder</Button>
      <Button onClick={() => setPublish(true)}>Publish</Button>
      <LintDialog open={lint} onClose={() => setLint(false)} />
      {publish && <PublishDialog open onClose={() => setPublish(false)} />}
    </>
  );
}

export function PublishVersionButton({ item }: { item: PublishTarget }) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <Button onClick={() => setOpen(true)}>Publish version</Button>
      {open && <PublishDialog open item={item} onClose={() => setOpen(false)} />}
    </>
  );
}
