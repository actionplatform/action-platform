"use client";

import { Download, Loader2, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { call } from "@/lib/call";
import type { Result } from "@/lib/result";

const TOAST_MS = 2500;

function Toast({ message }: { message: string | null }) {
  if (!message) return null;
  return createPortal(
    <div role="status" className="fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-md border border-border bg-surface px-3 py-2 text-sm shadow-lg">{message}</div>,
    document.body,
  );
}

function download(text: string, name: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/markdown;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

export type PromptButtonProps = {
  load: () => Promise<Result<string>>;
  filename: string;
  label?: string;
  title?: string;
  description?: string;
  copied?: string;
  variant?: "outline" | "default" | "ghost";
  size?: "sm" | "md";
};

export function PromptButton({
  load,
  filename,
  label = "Copy prompt",
  title = "Prompt",
  description = "Paste this into Claude Code, Codex, Gemini or any coding agent. It carries the rules, the context and the facts.",
  copied = "Prompt copied. Paste it into your coding agent.",
  variant = "outline",
  size,
}: PromptButtonProps) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    let live = true;
    setText(null);
    setError(null);
    call(load, (e) => ({ ok: false as const, error: e })).then((r) => {
      if (!live) return;
      if (r.ok) setText(r.data);
      else setError(r.error);
    });
    return () => { live = false; };
  }, [open, load]);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), TOAST_MS);
    return () => clearTimeout(timer);
  }, [toast]);

  const copy = async () => {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setToast(copied);
    } catch {
      setToast("Could not copy. Use Download .md.");
    }
  };

  return (
    <>
      <Button variant={variant} size={size} onClick={() => setOpen(true)}>
        <Sparkles className="size-4" strokeWidth={1.75} aria-hidden />
        {label}
      </Button>
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title={title}
        description={description}
        className="max-w-3xl"
        footer={
          <>
            <Button variant="ghost" onClick={() => setOpen(false)}>Close</Button>
            <Button variant="outline" onClick={() => text && download(text, filename)} disabled={!text}>
              <Download className="size-4" strokeWidth={1.75} aria-hidden />
              Download .md
            </Button>
            <Button onClick={copy} disabled={!text}>Copy</Button>
          </>
        }
      >
        {error ? (
          <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>
        ) : text === null ? (
          <span role="status" className="inline-flex items-center gap-2 text-sm text-secondary"><Loader2 className="size-4 animate-spin" aria-hidden />Preparing the prompt…</span>
        ) : (
          <pre aria-label="Prompt preview" tabIndex={0} className="max-h-[50vh] overflow-auto whitespace-pre-wrap break-words rounded-md border border-border bg-background p-3 font-mono text-xs leading-5">{text}</pre>
        )}
      </Dialog>
      <Toast message={toast} />
    </>
  );
}
